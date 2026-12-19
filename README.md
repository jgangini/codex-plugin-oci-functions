<p align="center">
  <img src="docs/assets/portada.png" alt="A white robot fox holding a red container" width="224">
</p>

<h3 align="center">OCI Functions Workbench</h3>

<p align="center">Build a Python function for Oracle Cloud Infrastructure and check how it handles an event before deploying it.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-165D63?style=flat-square" alt="MIT license"></a>
  <a href="plugins/plugin-oci-functions/plugin.json"><img src="https://img.shields.io/badge/Plugin-0.1.4-C74634?style=flat-square" alt="Plugin version 0.1.4"></a>
</p>

<p align="center"><strong>Technologies</strong></p>

<p align="center">
  <a href="plugins/plugin-oci-functions/templates/function/pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12-35648A?style=flat-square" alt="Python 3.12"></a>
  <a href="plugins/plugin-oci-functions/templates/function/uv.lock"><img src="https://img.shields.io/badge/uv-locked-6447AB?style=flat-square" alt="Dependencies locked with uv"></a>
  <a href="plugins/plugin-oci-functions/templates/function/func.py"><img src="https://img.shields.io/badge/Python_FDK-0.1.130-165D63?style=flat-square" alt="Python FDK 0.1.130"></a>
  <a href="docs/testing.md#test-the-built-image"><img src="https://img.shields.io/badge/Docker-optional-24628A?style=flat-square" alt="Docker for optional image tests"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/installation.md">Installation</a> ·
  <a href="docs/tutorial.md">Tutorial</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/testing.md">Testing</a>
</p>

## Quick start

Use the command line directly from a clone, or [install the Codex plugin](docs/installation.md). Both use the same templates and tests. For a local run you need PowerShell, uv, Python 3.12 and access to the locked packages through a cache or package index. No cloud account or Docker daemon is required.

From the repository root, create a temporary Function project and send a sample object creation event to the Python Function Development Kit (FDK).

```powershell
$cli = (Resolve-Path './plugins/plugin-oci-functions/scripts/functions.py').Path
$fnRoot = Join-Path ([IO.Path]::GetTempPath()) ("example-" + [guid]::NewGuid().ToString('N'))
uv run --no-project --python 3.12 python $cli init --root $fnRoot --name example
uv run --no-project --python 3.12 python $cli bootstrap --root $fnRoot
uv run --no-project --python 3.12 python $cli test --root $fnRoot
uv run --no-project --python 3.12 python $cli invoke --root $fnRoot --event "$fnRoot/fixtures/object-create.json"
```

Expect two passing tests and a response containing `{"eventID": "example-create-1", "status": "accepted"}`. The sample validates the event identifier. It does not fetch a file or write to a bucket. Keep `$fnRoot` for the [tutorial](docs/tutorial.md).

## What to check before deployment

| Question | How to check |
| --- | --- |
| Does the handler reject incomplete events? | Run `test` or pass a synthetic JSON file to `invoke`. |
| Does the packaged handler start in its image? | Use `build` and `smoke` with a local Docker engine. The probe checks the HTTP status and the complete response. |
| Which published image should the deployment use? | After an authorized push, `release-inputs` looks up the regional image ID and digest. The deployment stays under your infrastructure workflow. |

## Documentation

- [Installation](docs/installation.md) covers the CLI, OCI Local and the standalone plugin.
- [Tutorial](docs/tutorial.md) traces an accepted event and a rejection.
- [Architecture](docs/architecture.md) shows where the function runs and what crosses the container boundary.
- [Testing](docs/testing.md) covers the plugin suite, project tests and image verification.
- [Operations](docs/operations.md) explains how to check a registry image and find an invocation in logs.
