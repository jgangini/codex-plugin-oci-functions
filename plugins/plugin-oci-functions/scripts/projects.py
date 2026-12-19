import json
import os
from pathlib import Path
import re
import shutil
import subprocess


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "function"
FILES = (".dockerignore", ".gitignore", "Dockerfile", "func.yaml", "func.py",
         "pyproject.toml", "uv.lock", "requirements.txt", "app/events.py",
         "fixtures/object-create.json", "fixtures/compute-launch.json",
         "fixtures/streaming_test_message.json", "fixtures/streaming_expected.json",
         "tests/test_handler.py", "invoke_local.py")


def init(args):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,29}", args.name):
        raise ValueError("Use a 1–30 character lowercase function name.")
    root = args.root.resolve()
    pending = {}
    for name in FILES:
        target = root / name
        if not target.resolve().is_relative_to(root):
            raise ValueError(f"Template destination escapes root: {name}")
        data = (TEMPLATE / name).read_bytes()
        if name == "func.yaml":
            data = data.replace(b"__FN_NAME__", args.name.encode("ascii"))
        if target.exists():
            if target.read_bytes() != data:
                raise ValueError(f"Existing file differs: {name}. Existing work was preserved.")
        else:
            pending[target] = data
    for target, data in pending.items():
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as stream:
            stream.write(data)
    return {"created": len(pending), "root": str(root)}


def run(root, argv):
    subprocess.run(argv, cwd=root, check=True)


def bootstrap(args):
    group = ["--group", "oci"] if args.with_oci else []
    run(args.root, ["uv", "sync", "--locked", *group])


def test_project(args):
    run(args.root, ["uv", "run", "--locked", "python", "-m", "pytest", "-q"])


def invoke(args):
    run(args.root, ["uv", "run", "--locked", "python", "invoke_local.py", str(args.event.resolve())])


EXPORT_MARKER = "# plugin-oci-functions: locked runtime export"


def verify_runtime_export(root):
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    marked_copy = EXPORT_MARKER + "\nCOPY requirements.txt ."
    if marked_copy not in dockerfile:
        # The 0.1.2 scaffold predates the marker. Recognize its complete recipe
        # while leaving unrelated Dockerfiles in the caller's control.
        template = (TEMPLATE / "Dockerfile").read_text(encoding="utf-8")
        if dockerfile != template.replace(EXPORT_MARKER + "\n", "", 1):
            return
    arguments = ["uv", "export", "--locked", "--no-dev", "--no-emit-project",
                 "--no-header", "--format", "requirements-txt"]
    expected = subprocess.run(arguments, cwd=root, check=True, text=True,
                              encoding="utf-8", stdout=subprocess.PIPE).stdout
    actual = (root / "requirements.txt").read_text(encoding="utf-8")
    if actual.strip() != expected.strip():
        fix = " ".join([*arguments, "--output-file", "requirements.txt"])
        raise ValueError(f"requirements.txt differs from uv.lock. Regenerate in the Function directory: {fix}")


def check_image(image):
    pattern = r"[a-z0-9][a-z0-9./_-]*:[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}"
    if not re.fullmatch(pattern, image) or image.lower().endswith(":latest"):
        raise ValueError("Specify a versioned image (not latest), for example sample:0.1.0.")


def build(args):
    check_image(args.image)
    verify_runtime_export(args.root)
    run(args.root, ["docker", "buildx", "build", "--platform", "linux/amd64", "--provenance=false",
                    "--load", "--tag", args.image, "."])


def read_fixture(root, name):
    file = (root / name).resolve()
    if not file.is_relative_to(root.resolve()):
        raise ValueError("Smoke fixtures must be inside the Function directory.")
    return json.loads(file.read_text(encoding="utf-8-sig"))


def local_fdk(root, image):
    fmt = "{{.Id}} {{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}}"
    info = subprocess.run(["docker", "image", "inspect", "--format", fmt, image],
                          cwd=root, text=True, stdout=subprocess.PIPE, check=True)
    image_id, platform, command = info.stdout.strip().split(" ", 2)
    if platform != "linux/amd64" or not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
        raise ValueError("Expected a local linux/amd64 image with a valid ID.")
    entry = json.loads(command)
    if not (isinstance(entry, list) and len(entry) == 3 and all(isinstance(arg, str) for arg in entry)
            and entry[0].endswith("/fdk") and entry[1].endswith(".py") and entry[2].isidentifier()):
        raise ValueError("Expected an exec-form Python FDK entrypoint: /path/fdk, file.py, handler.")
    return image_id, entry


def smoke(args):
    check_image(args.image)
    if (args.event is None) != (args.expect is None):
        raise ValueError("Provide both --event and --expect or neither for the scaffold.")
    if args.event is None:
        event = {"eventID": "container-smoke"}
        expected = {**event, "status": "accepted"}
    else:
        event = read_fixture(args.root, args.event)
        expected = read_fixture(args.root, args.expect)
    image_id, entry = local_fdk(args.root, args.image)
    program = Path(__file__).with_name("fdk_socket_smoke.py").read_text(encoding="utf-8")
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--pull", "never", "-i",
                    "--entrypoint", "python3", image_id, "-c", program], cwd=args.root,
                   input=json.dumps([entry, event, expected], allow_nan=False), text=True, check=True)


def oci_executable(root):
    relative = "Scripts/oci.exe" if os.name == "nt" else "bin/oci"
    local = root / ".venv" / relative
    return str(local.resolve()) if local.is_file() else shutil.which("oci")


def environment(root):
    names = ("pyproject.toml", "uv.lock", "func.yaml", "Dockerfile")
    tools = {name: shutil.which(name) for name in ("uv", "docker", "fn")}
    tools["oci"] = oci_executable(root)
    return {"project_files": {name: (root / name).is_file() for name in names}, "tools": tools}
