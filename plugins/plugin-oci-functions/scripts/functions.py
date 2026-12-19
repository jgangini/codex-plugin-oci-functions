"""Development and release preparation for an explicitly selected OCI Function."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import cloud
import projects


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True)
    project = argparse.ArgumentParser(add_help=False)
    project.add_argument("--root", type=Path, required=True)

    def command(name, action):
        cmd = sub.add_parser(name, help=DESCRIPTIONS[name], parents=[project])
        cmd.set_defaults(action=action)
        return cmd

    command("init", projects.init).add_argument("--name", required=True)
    command("bootstrap", projects.bootstrap).add_argument("--with-oci", action="store_true")
    command("test", projects.test_project)
    command("invoke", projects.invoke).add_argument("--event", required=True, type=Path)
    command("build", projects.build).add_argument("--image", required=True)

    smoke = command("smoke", projects.smoke)
    smoke.add_argument("--image", required=True)
    smoke.add_argument("--event", type=Path, help="Synthetic JSON input relative to --root")
    smoke.add_argument("--expect", type=Path, help="Expected JSON file relative to --root")

    doctor = command("doctor", cloud.doctor)
    doctor.add_argument("--live", action="store_true")
    release = command("release-inputs", cloud.release_inputs)
    logs = command("logs", cloud.logs)
    for cmd in (doctor, release, logs):
        live_only = cmd is not doctor
        cmd.add_argument("--config-file", type=Path, required=live_only)
        cmd.add_argument("--profile", default="DEFAULT")
        cmd.add_argument("--region", required=live_only)
        cmd.add_argument("--compartment", required=live_only)
    for flag in ("repository", "tag", "digest"):
        release.add_argument("--" + flag, required=True)
    for flag in ("log-group", "log-id", "function", "request-id"):
        logs.add_argument("--" + flag, required=True)
    return cli


DESCRIPTIONS = {"init": "Create a project from the packaged Python FDK template",
                "bootstrap": "Synchronize project dependencies using the checked-in uv.lock",
                "test": "Exercise the project's tests with its locked environment",
                "invoke": "Run an OCI event or Streaming batch through the local FDK",
                "build": "Build and load a linux/amd64 image locally",
                "smoke": "Check an approved local image's FDK entrypoint with Docker networking disabled",
                "doctor": "Inspect project readiness and optionally read the OCI compartment",
                "release-inputs": "Resolve a regional OCIR release to Deploy Studio inputs",
                "logs": "Find the last hour of log entries for one invocation"}


def main():
    args = parser().parse_args()
    try:
        result = args.action(args)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if result is not None:
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
