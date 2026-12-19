# Testing

Choose the check that matches the change. A successful handler test covers application logic. The image test also exercises packaging and startup.

## Verify the plugin

From the repository root, run the standard library suite with Python 3.12.

```powershell
python -B -m unittest discover -s tests -v
```

The checks use temporary projects and simulated external commands. This suite needs neither a Docker daemon nor an OCI account.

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

`doctor` checks for uv, `pyproject.toml`, `uv.lock`, `func.yaml` and `Dockerfile`. It lists tool paths. A missing Docker or Fn executable alone does not fail that check. The generated pytest suite checks both Object Storage and Compute events, missing IDs, binary messages, malformed batches and mixed inputs. Existing handlers stay intact when you rerun `init`. Compare the template in a fresh directory before updating an existing project.

## Test a Streaming batch

The [Service Connector Hub example](https://github.com/jgangini/oracle-cloud/tree/098428ba467e4fa88d7676189313877a24546d14/oci-service-connector-hub-oci-streaming) and the [generated test](../plugins/plugin-oci-functions/templates/function/tests/test_handler.py) both use `pytest.mark.asyncio` and `fixtures.setup_fn_call`. The [template](../plugins/plugin-oci-functions/templates/function/func.yaml) keeps schema version `20180708` and the same FDK entrypoint. It uses the project's Docker image, 256 MB of memory and a 30-second timeout by default.

The [original streaming_test_message.json](https://github.com/jgangini/oracle-cloud/blob/098428ba467e4fa88d7676189313877a24546d14/oci-service-connector-hub-oci-streaming/streaming_test_message.json) stays outside the plugin. The [synthetic batch](../plugins/plugin-oci-functions/templates/function/fixtures/streaming_test_message.json) has the same envelope. Each record needs nonblank `stream` and `partition` strings, nonnegative integer `offset` and `timestamp`, and a nonempty Base64 `value`. The Base64 `key` may be absent or null. Malformed records, empty arrays and mixed batches return HTTP 400.

Run the synthetic batch locally. To add the original to pytest, save the linked raw JSON in a separate directory and run the second block there with the same PowerShell session.

```powershell
uv run --no-project --python 3.12 python $cli invoke --root $fnRoot --event "$fnRoot/fixtures/streaming_test_message.json"
```

```powershell
$previous = $env:OCI_STREAMING_TEST_FILE
try {
  $env:OCI_STREAMING_TEST_FILE = (Resolve-Path ./streaming_test_message.json -ErrorAction Stop).Path
  uv run --no-project --python 3.12 python $cli test --root $fnRoot
} finally {
  $env:OCI_STREAMING_TEST_FILE = $previous
}
```

Both cases must match `{"status":"accepted","records":3,"operations":{"I":1,"U":1,"D":1}}`. The handler reads `op_type` from decoded JSON. Binary data and unrecognized operations count as `other`. The response omits keys and message bodies. Counts describe messages received. The template does not execute DML or deduplicate retries. Before adding writes, validate the whole batch and handle repeated deliveries by stream, partition and offset.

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
uv run --no-project --python 3.12 python $cli smoke --root $fnRoot --image $image --event fixtures/streaming_test_message.json --expect fixtures/streaming_expected.json
```

| Symptom | Next check |
| --- | --- |
| Export differs from the lock | Regenerate the runtime export following [Operations](operations.md#keep-the-image-dependencies-in-sync) and rebuild. |
| Unsupported entrypoint | Inspect the image's Docker configuration. The command expects an FDK executable ending in `/fdk`, a Python file and a handler name. Use the project's own harness for other launchers. |
| FDK exits before listening | Check the packaged imports, the handler path and the files allowed by `.dockerignore`. |
| Response differs | Compare the entire expected JSON with the handler contract, including types and extra fields. |

The [socket probe](architecture.md#what-the-image-test-proves) runs without container networking. Use a separate authorized integration test for service permissions or real event delivery.
