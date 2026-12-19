"""Read an FDK command and two synthetic JSON fixtures from stdin in the local image."""
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def check_response(status, body, expected):
    if status != 200:
        raise ValueError(f"Expected HTTP 200 from the FDK, got {status}.")
    if json.dumps(body, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
        raise ValueError("FDK response differs from the expected JSON.")


def smoke(entrypoint, event, expected):
    path = Path("/tmp/fdk-workbench.sock")
    env = dict(os.environ, FN_FORMAT="http-stream", FN_LISTENER=f"unix:{path}")
    server = subprocess.Popen(entrypoint, env=env)
    try:
        for _ in range(100):
            if path.exists():
                break
            if server.poll() is not None:
                raise RuntimeError(f"FDK stopped before accepting requests: {server.returncode}")
            time.sleep(0.1)
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(5)
            client.connect(str(path))
            connection = HTTPConnection("localhost", timeout=5)
            connection.sock = client
            deadline = datetime.now(timezone.utc) + timedelta(seconds=10)
            headers = {"Content-Type": "application/json", "Fn-Call-Id": "container-smoke",
                       "Fn-Deadline": deadline.isoformat().replace("+00:00", "Z")}
            connection.request("POST", "/call", json.dumps(event), headers)
            reply = connection.getresponse()
            body = json.loads(reply.read()) if reply.status == 200 else None
            check_response(reply.status, body, expected)
            print("FDK socket HTTP 200 and expected application response.")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == "__main__":
    smoke(*json.load(sys.stdin))
