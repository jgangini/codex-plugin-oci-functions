from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import struct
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


class DistributionTests(unittest.TestCase):
    def test_manifest_paths(self):
        manifest = json.loads((PACKAGE / ".codex-plugin/plugin.json").read_text())
        for key in ("composerIcon", "logo"):
            icon = (PACKAGE / manifest["interface"][key]).read_bytes()
            self.assertGreater(len(icon), 64)
            self.assertLessEqual(len(icon), 5 * 1024 * 1024)
            self.assertTrue(icon.startswith(b"\x89PNG\r\n\x1a\n"))
            width, height = struct.unpack(">II", icon[16:24])
            self.assertEqual(width, height)
            self.assertTrue(48 <= width <= 4096)
        self.assertLessEqual(len(manifest["interface"]["shortDescription"]), 30)
        self.assertTrue((PACKAGE / manifest["skills"] / "oci-functions/SKILL.md").is_file())

    def test_standalone_template_and_manifests(self):
        root = PACKAGE.parents[1]
        catalog = json.loads((root / ".agents/plugins/marketplace.standalone.json").read_text())
        self.assertEqual("oci-functions-local", catalog["name"])
        item, = catalog["plugins"]
        self.assertEqual("local", item["source"]["source"])
        self.assertEqual(PACKAGE, (root / item["source"]["path"]).resolve())
        native = json.loads((PACKAGE / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        portable = json.loads((PACKAGE / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(item["name"], native["name"])
        for key in ("name", "version", "description", "author", "license"):
            self.assertEqual(native[key], portable[key])
        self.assertEqual(native["interface"], portable["extensions"]["com.openai"]["interface"])
        self.assertEqual(native["interface"]["category"], item["category"])

    def test_cli_runs_outside_checkout_and_init_is_repeatable(self):
        with tempfile.TemporaryDirectory() as temp:
            cmd = [sys.executable, str(PACKAGE / "scripts/functions.py"), "init",
                   "--root", "demo", "--name", "demo"]
            for expected in (len(projects.FILES), 0):
                result = subprocess.run(cmd, cwd=temp, capture_output=True, text=True, check=True)
                self.assertEqual(expected, json.loads(result.stdout)["created"])
            self.assertIn("name: demo", (Path(temp) / "demo/func.yaml").read_text())
            for name in ("object-create.json", "compute-launch.json",
                         "streaming_test_message.json", "streaming_expected.json"):
                self.assertEqual((projects.TEMPLATE / "fixtures" / name).read_bytes(),
                                 (Path(temp) / "demo/fixtures" / name).read_bytes())

    def test_conflicting_file_preserved_without_partial_init(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "func.py").write_text("custom")
            with self.assertRaisesRegex(ValueError, "Existing file differs"):
                projects.init(SimpleNamespace(root=root, name="demo"))
            self.assertEqual(["func.py"], [p.name for p in root.iterdir()])
            self.assertEqual("custom", (root / "func.py").read_text())

    def test_clean_checkout_ready_offline(self):
        with tempfile.TemporaryDirectory() as temp:
            args = SimpleNamespace(root=Path(temp), name="demo", live=False)
            with redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                cloud.doctor(args)
            projects.init(args)
            with patch("shutil.which", return_value="cli"), patch.object(cloud, "oci") as network:
                self.assertTrue(all(cloud.doctor(args)["project_files"].values()))
                network.assert_not_called()


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(digest="sha256:" + "a" * 64, tag="v1", repository="team/tool",
                                    compartment="ocid1.compartment.oc1..demo")
        self.image_id = "ocid1.containerimage.oc1.iad.example"
        self.image = {"digest": self.args.digest, "repository-name": self.args.repository,
                      "compartment-id": self.args.compartment, "id": self.image_id}

    def test_handoff_and_query_filters(self):
        with patch.object(cloud, "oci", return_value={"items": [self.image]}) as query:
            result = cloud.release_inputs(self.args)
        self.assertEqual({"function_image_ocid": self.image_id, "function_image_digest": self.args.digest}, result)
        command = query.call_args.args[1]
        self.assertEqual(self.args.digest, command[command.index("--image-digest") + 1])
        self.assertEqual(self.args.tag, command[command.index("--image-version") + 1])

    def test_ambiguous_or_mismatched_image_rejected(self):
        for result in ([], [self.image, self.image], [dict(self.image, digest="sha256:" + "b" * 64)]):
            with self.subTest(result=result), patch.object(cloud, "oci", return_value={"items": result}):
                with self.assertRaises(ValueError):
                    cloud.release_inputs(self.args)

    def test_latest_rejected_before_lookup(self):
        self.args.tag = "latest"
        with patch.object(cloud, "oci") as query, self.assertRaises(ValueError):
            cloud.release_inputs(self.args)
        query.assert_not_called()

    def test_logging_metadata_excludes_event_content(self):
        args = SimpleNamespace(compartment=self.args.compartment, log_group="ocid1.loggroup.oc1.iad.g",
                               log_id="ocid1.log.oc1.iad.l", function="ocid1.fnfunc.oc1.iad.f",
                               request_id="/demo/1")
        sample = {"id": "entry", "time": "timestamp", "data": {"src": "STDERR", "message": "private",
                                                              "opcRequestId": args.request_id}}
        with patch.object(cloud, "oci", return_value={"results": [{"data": {"logContent": sample}}]}):
            result = cloud.logs(args)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual("/demo/1", result["entries"][0]["request_id"])
