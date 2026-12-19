import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[1] / "plugins" / "plugin-oci-functions"
sys.path.insert(0, str(PACKAGE / "scripts"))

import cloud
import projects


class BuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.args = SimpleNamespace(root=self.root, name="sample", image="sample:0.1.0")
        projects.init(self.args)

    def test_generated_build_checks_hashes_before_docker(self):
        req = self.root / "requirements.txt"
        content = req.read_text(encoding="utf-8")
        with patch.object(projects.subprocess, "run", return_value=SimpleNamespace(stdout=content)) as run:
            projects.build(self.args)
            self.assertEqual(["uv", "export", "--locked"], run.call_args_list[0].args[0][:3])
            self.assertEqual("docker", run.call_args_list[1].args[0][0])
            run.reset_mock()
            req.write_text("fdk==0.1.1", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs from uv.lock"):
                projects.build(self.args)
            self.assertEqual(run.call_count, 1)
            self.assertEqual("fdk==0.1.1", req.read_text())

    def test_unmarked_release_012_still_checks_the_lock(self):
        dockerfile = self.root / "Dockerfile"
        dockerfile.write_text(dockerfile.read_text().replace(projects.EXPORT_MARKER + "\n", ""), encoding="utf-8")
        with patch.object(projects.subprocess, "run", return_value=SimpleNamespace(stdout="changed")):
            with self.assertRaisesRegex(ValueError, "differs from uv.lock"):
                projects.build(self.args)

    def test_unrelated_project_owns_its_build(self):
        (self.root / "Dockerfile").write_text("FROM native/runtime\nCOPY requirements.txt .\n")
        with patch.object(projects.subprocess, "run") as run:
            projects.build(self.args)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][:3], ["docker", "buildx", "build"])

    def test_doctor_reports_same_executable_as_live_command(self):
        config = self.root / "mock-config"
        config.touch()
        self.args.config_file = config
        self.args.region = "example-region"
        self.args.profile = "DEFAULT"
        self.args.live = False
        local = self.root / ".venv" / ("Scripts/oci.exe" if os.name == "nt" else "bin/oci")
        local.parent.mkdir(parents=True)
        with patch("shutil.which", return_value="path-oci"):
            self.assertEqual(cloud.doctor(self.args)["tools"]["oci"], "path-oci")
            local.touch()
            effective = cloud.doctor(self.args)["tools"]["oci"]
            self.assertEqual(effective, str(local.resolve()))
            response = subprocess.CompletedProcess(["oci"], 0, stdout=json.dumps({"data": []}))
            with patch.object(cloud.subprocess, "run", return_value=response) as run:
                self.assertEqual(cloud.oci(self.args, ["iam", "region", "list"]), [])
                self.assertEqual(run.call_args.args[0][0], effective)
