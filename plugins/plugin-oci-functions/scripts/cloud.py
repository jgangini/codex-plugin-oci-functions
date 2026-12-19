from datetime import datetime, timedelta, timezone
import json
import re
import subprocess

from projects import environment, oci_executable


def oci(args, command):
    if not args.region or not args.config_file:
        raise ValueError("Live queries require --region and --config-file.")
    if not args.config_file.is_file():
        raise ValueError("OCI config file not found.")
    executable = oci_executable(args.root)
    if not executable:
        raise ValueError("OCI CLI unavailable. Use bootstrap --with-oci.")
    options = ["--config-file", str(args.config_file.resolve()), "--profile", args.profile,
               "--region", args.region, "--output", "json"]
    completed = subprocess.run([executable, *command, *options], check=True, cwd=args.root,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    return json.loads(completed.stdout)["data"]


def check_id(value, kind):
    if not re.fullmatch(rf"ocid1\.{kind}\.[a-z0-9-]+\.[a-z0-9-]*\.[a-zA-Z0-9_-]+", value):
        raise ValueError(f"Expected a {kind} OCID.")
    return value


def doctor(args):
    result = environment(args.root)
    if args.live:
        check_id(args.compartment or "", "compartment")
        result["compartment_state"] = oci(args, ["iam", "compartment", "get", "--compartment-id",
                                                  args.compartment])["lifecycle-state"]
    if not all(result["project_files"].values()) or not result["tools"]["uv"]:
        print(json.dumps(result, indent=2))
        raise ValueError("Incomplete Function project or missing uv.")
    return result


def release_inputs(args):
    check_id(args.compartment, "compartment")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", args.digest):
        raise ValueError("Expected a sha256 manifest digest.")
    if args.tag.lower() == "latest" or not re.fullmatch(r"[\w][\w.-]{0,127}", args.tag, re.ASCII):
        raise ValueError("Supply a release tag other than latest.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]*", args.repository):
        raise ValueError("Invalid OCIR repository name.")
    result = oci(args, ["artifacts", "container", "image", "list", "--compartment-id", args.compartment,
                        "--repository-name", args.repository, "--image-version", args.tag,
                        "--image-digest", args.digest, "--lifecycle-state", "AVAILABLE", "--all"])
    rows = [row for row in result["items"] if row["digest"] == args.digest
            and row["repository-name"] == args.repository and row["compartment-id"] == args.compartment]
    if len(rows) != 1:
        raise ValueError(f"Expected one registry image, found {len(rows)}.")
    return {"function_image_ocid": check_id(rows[0]["id"], "containerimage"),
            "function_image_digest": args.digest}


def logs(args):
    scope = "/".join([check_id(args.compartment, "compartment"), check_id(args.log_group, "loggroup"),
                      check_id(args.log_id, "log")])
    check_id(args.function, "fnfunc")
    if not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,256}", args.request_id):
        raise ValueError("Invalid invocation request ID.")
    query = (f'search "{scope}" | where data.functionId = \'{args.function}\' '
             f'and data.opcRequestId = \'{args.request_id}\'')
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=60)
    data = oci(args, ["logging-search", "search-logs", "--search-query", query, "--limit", "100",
                      "--time-start", start.isoformat(), "--time-end", end.isoformat()])
    rows = []
    for result in data["results"]:
        entry = result["data"]["logContent"]
        rows.append({"time": entry["time"], "id": entry["id"], "stream": entry["data"].get("src"),
                     "request_id": entry["data"].get("opcRequestId")})
    return {"last_minutes": 60, "limit": 100, "entries": rows}
