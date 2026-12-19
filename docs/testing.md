# Testing

Choose the check that matches the change. A successful handler test covers application logic. The image test also exercises packaging and startup.

## Verify the plugin

From the repository root, run the standard library suite with Python 3.12.

```powershell
python -B -m unittest discover -s tests -v
```

Version 0.1.4 has 20 checks. They use temporary projects and simulated external commands. This suite needs neither a Docker daemon nor an OCI account.

| Test file | What it checks |
| --- | --- |
| [test_workbench.py](../tests/test_workbench.py) | Manifest consistency, assets, project creation, registry disambiguation and log output fields. |
| [test_build.py](../tests/test_build.py) | Lock drift, custom Dockerfiles and OCI CLI selection. |
| [test_smoke.py](../tests/test_smoke.py) | Fixture paths, platform checks, Docker arguments, FDK invocation and response mismatches. |

## Verify a Function project

Use the [quick start](../README.md#quick-start) to initialize `$cli` and `$fnRoot` in PowerShell. With the project dependencies installed, run these commands whenever the handler changes.

```powershell
uv run --no-project --python 3.12 python $cli doctor --root $fnRoot
uv run --no-project --python 3.12 python $cli test --root $fnRoot
```

`doctor` checks for uv, `pyproject.toml`, `uv.lock`, `func.yaml` and `Dockerfile`. It lists tool paths. A missing Docker or Fn executable alone does not fail that check. The scaffold's two tests expect an accepted event with the original ID and HTTP 400 for a missing ID.

## Test a Streaming batch

The [Service Connector Hub example](https://github.com/jgangini/oracle-cloud/tree/098428ba467e4fa88d7676189313877a24546d14/oci-service-connector-hub-oci-streaming) and the [generated test](../plugins/plugin-oci-functions/templates/function/tests/test_handler.py) both use `pytest.mark.asyncio` and `fixtures.setup_fn_call`. The [template](../plugins/plugin-oci-functions/templates/function/func.yaml) keeps schema version `20180708` and the same FDK entrypoint. It uses the project's Docker image, 256 MB of memory and a 30-second timeout by default.

The [Streaming fixture](https://github.com/jgangini/oracle-cloud/blob/098428ba467e4fa88d7676189313877a24546d14/oci-service-connector-hub-oci-streaming/streaming_test_message.json) contains an array of three records. The sample handler accepts a single object with an `eventID`, so that array returns HTTP 400. The plugin does not bundle those records or run the example's database writes.

For a project that consumes Streaming, first implement its batch handler. Create a synthetic `fixtures/streaming_test_message.json` under `$fnRoot` using your connector's fields and encoded data. Keep external writes behind a test double. Exercise the handler locally from PowerShell.

```powershell
$batch = Join-Path $fnRoot 'fixtures/streaming_test_message.json'
uv run --no-project --python 3.12 python $cli invoke --root $fnRoot --event $batch
```

In the project's asynchronous test, check the expected result for each record and the behavior for malformed input. A 200 response alone cannot establish that every record was processed.

## Test the built image

Use an approved local Docker environment with Buildx, Linux AMD64 execution support and access to the base images and packages needed during the build. The image test runs code from the image. Use only trusted images and synthetic fixtures.

```powershell
$image = 'example:0.1.0'
uv run --no-project --python 3.12 python $cli build --root $fnRoot --image $image
if ($LASTEXITCODE) { throw 'Build failed. Stop before testing any previously tagged image.' }
uv run --no-project --python 3.12 python $cli smoke --root $fnRoot --image $image
```

The default event carries `eventID` equal to `container-smoke`. The expected result is `{"eventID":"container-smoke","status":"accepted"}`. Look for `FDK socket HTTP 200 and expected application response.` and exit code `0`.

For a custom response, supply both files relative to `--root`. This example uses the [tutorial](tutorial.md) event and writes a matching expectation.

```powershell
Set-Content -LiteralPath "$fnRoot/fixtures/expected.json" -Encoding ascii -Value '{"eventID":"example-create-1","status":"accepted"}'
uv run --no-project --python 3.12 python $cli smoke --root $fnRoot --image $image --event fixtures/object-create.json --expect fixtures/expected.json
```

| Symptom | Next check |
| --- | --- |
| Export differs from the lock | Regenerate the runtime export following [Operations](operations.md#keep-the-image-dependencies-in-sync) and rebuild. |
| Unsupported entrypoint | Inspect the image's Docker configuration. The command expects an FDK executable ending in `/fdk`, a Python file and a handler name. Use the project's own harness for other launchers. |
| FDK exits before listening | Check the packaged imports, the handler path and the files allowed by `.dockerignore`. |
| Response differs | Compare the entire expected JSON with the handler contract, including types and extra fields. |

The [socket probe](architecture.md#what-the-image-test-proves) runs without container networking. Use a separate authorized integration test for service permissions or real event delivery.
