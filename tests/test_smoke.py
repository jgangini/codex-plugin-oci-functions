import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[1] / "plugins" / "plugin-oci-functions"
sys.path.insert(0, str(PACKAGE / "scripts"))

import fdk_socket_smoke
import functions
import projects


class SmokeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.args = functions.parser().parse_args(["smoke", "--root", tmp.name, "--image", "sample:v1"])
        self.image_id = "sha256:" + "a" * 64
        self.entry = ["/custom/bin/fdk", "/function/main.py", "process"]
        self.inspect = f"{self.image_id} linux/amd64 {json.dumps(self.entry)}"
        run = patch.object(projects.subprocess, "run", return_value=SimpleNamespace(stdout=self.inspect))
        self.run = run.start()
        self.addCleanup(run.stop)

    def test_local_image_id_and_scaffold_contract(self):
        self.args.action(self.args)
        inspect, run = self.run.call_args_list
        self.assertEqual(["docker", "image", "inspect"], inspect.args[0][:3])
        self.assertEqual("sample:v1", inspect.args[0][-1])
        self.assertEqual(["docker", "run", "--rm", "--network", "none", "--pull", "never", "-i",
                          "--entrypoint", "python3", self.image_id, "-c"], run.args[0][:-1])
        self.assertIn("smoke(*json.load(sys.stdin))", run.args[0][-1])
        self.assertTrue(run.kwargs["check"])
        self.assertEqual([self.entry, {"eventID": "container-smoke"},
                          {"eventID": "container-smoke", "status": "accepted"}], json.loads(run.kwargs["input"]))

    def test_custom_json_is_passed_via_stdin(self):
        self.args.event, self.args.expect = Path("event.json"), Path("expected.json")
        (self.root / self.args.event).write_text('{"id": "fixture-correlation-4711"}')
        (self.root / self.args.expect).write_text('{"ok": true}')
        projects.smoke(self.args)
        run = self.run.call_args
        self.assertNotIn("fixture-correlation-4711", str(run.args[0]))
        self.assertEqual([self.entry, {"id": "fixture-correlation-4711"}, {"ok": True}], json.loads(run.kwargs["input"]))

    def test_batch_keeps_record_order_and_metadata(self):
        self.args.root = projects.TEMPLATE
        self.args.event = Path("fixtures/streaming_test_message.json")
        self.args.expect = Path("fixtures/streaming_expected.json")
        projects.smoke(self.args)
        entry, records, expected = json.loads(self.run.call_args.kwargs["input"])
        self.assertEqual(self.entry, entry)
        self.assertEqual([100, 101, 102], [r["offset"] for r in records])
        self.assertEqual(len(records), expected["records"])
        self.assertEqual({"I": 1, "U": 1, "D": 1}, expected["operations"])

    def test_fixture_pair_and_directory_required_before_docker(self):
        self.args.event = Path("../outside.json")
        for expected in (None, Path("expected.json")):
            self.args.expect = expected
            with self.assertRaises(ValueError):
                projects.smoke(self.args)
        self.run.assert_not_called()

    def test_latest_rejected_before_build_or_smoke(self):
        self.args.image = "example:latest"
        for command in (projects.build, projects.smoke):
            with self.assertRaisesRegex(ValueError, "latest"):
                command(self.args)
        self.run.assert_not_called()

    def test_wrong_architecture_or_unsupported_launcher_is_never_run(self):
        for bad in (self.inspect.replace("amd64", "arm64"), self.inspect.replace("/fdk", "/sh"),
                    self.inspect.replace(self.image_id, "mutable:v2")):
            self.run.return_value.stdout = bad
            with self.assertRaises(ValueError):
                projects.smoke(self.args)
        self.assertTrue(all(call.args[0][1] == "image" for call in self.run.call_args_list))

    def test_probe_starts_discovered_fdk_and_checks_handler_reply(self):
        probe = fdk_socket_smoke
        with (patch.object(probe.subprocess, "Popen") as start,
              patch.object(probe.Path, "exists", return_value=True),
              patch.object(probe.socket, "AF_UNIX", 1, create=True),
              patch.object(probe.socket, "socket"),
              patch.object(probe, "HTTPConnection") as http):
            connection = http.return_value
            reply = connection.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b'{"ok":false}'
            with self.assertRaisesRegex(ValueError, "differs"):
                probe.smoke(self.entry, {"key": "example"}, {"ok": True})
            self.assertEqual(self.entry, start.call_args.args[0])
            self.assertEqual("http-stream", start.call_args.kwargs["env"]["FN_FORMAT"])
            method, route, body, _ = connection.request.call_args.args
            self.assertEqual(("POST", "/call", {"key": "example"}), (method, route, json.loads(body)))
            start.return_value.terminate.assert_called_once()
            start.return_value.wait.assert_called_once_with(timeout=5)
            reply.status = 400
            reply.read.return_value = b"Invalid event"
            with self.assertRaisesRegex(ValueError, "got 400"):
                probe.smoke(self.entry, [], {})

    def test_response_requires_exact_json_and_http_success(self):
        expected = {"ok": True, "id": 3}
        fdk_socket_smoke.check_response(200, {"id": 3, "ok": True}, expected)
        for status, body in ((201, expected), (200, dict(expected, extra="unexpected")),
                             (200, dict(expected, ok=1)), (200, {"ok": True})):
            with self.assertRaises(ValueError):
                fdk_socket_smoke.check_response(status, body, expected)
