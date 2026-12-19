# Check how a Function handles an object creation event

Use a synthetic event to verify that the handler returns the same event ID a caller sent. Then remove the identifier to check what a producer sees when its data is incomplete.

## Prepare the example

Complete the [quick start](../README.md#quick-start) in PowerShell and keep the same session. It sets `$cli` and `$fnRoot`, installs the locked dependencies into the example project and runs its pytest suite. The [installation guide](installation.md) explains the optional Codex setup.

## Trace the accepted event

Inspect the [sample event](../plugins/plugin-oci-functions/templates/function/fixtures/object-create.json). The resource name represents an example upload. The handler only uses `eventID`.

```powershell
$sample = Join-Path $fnRoot 'fixtures/object-create.json'
$event = Get-Content -LiteralPath $sample -Raw | ConvertFrom-Json
$event.eventID
uv run --no-project --python 3.12 python $cli invoke --root $fnRoot --event $sample
$LASTEXITCODE
```

The first line of application output is `example-create-1`. The handler returns the following JSON, and the command exits with code `0`.

```json
{"eventID": "example-create-1", "status": "accepted"}
```

## Compare a single event with a batch

Repeat the invocation with `"$fnRoot/fixtures/compute-launch.json"`. The Compute event returns `example-launch-1`. The same single-event contract applies across OCI services.

Now pass `"$fnRoot/fixtures/streaming_test_message.json"` to `--event`. The array represents a Service Connector Hub delivery. Check the response against [streaming_expected.json](../plugins/plugin-oci-functions/templates/function/fixtures/streaming_expected.json). For a negative test, change the second value to `!` in a copy. A single invalid Base64 field rejects the entire batch. See [Testing](testing.md#test-a-streaming-batch) for the original example.

## Check a missing identifier

Write a separate fixture so the original stays available. An empty object is valid JSON but has no `eventID`.

```powershell
$invalid = Join-Path $fnRoot 'fixtures/missing-id.json'
Set-Content -LiteralPath $invalid -Value '{}' -Encoding ascii
uv run --no-project --python 3.12 python $cli invoke --root $fnRoot --event $invalid
$LASTEXITCODE
```

Expect `Invalid event` and a nonzero exit code. The CLI may also report that the invocation process failed. Run the accepted event again to confirm the failure belongs to the input.

## How the decision works

[The invocation helper](../plugins/plugin-oci-functions/templates/function/invoke_local.py) reads the fixture and calls the FDK test harness. [The handler](../plugins/plugin-oci-functions/templates/function/func.py) parses the JSON. [The event validator](../plugins/plugin-oci-functions/templates/function/app/events.py) requires a nonblank string identifier for individual events and checks each record in a batch. On rejection the handler returns HTTP 400, which the [project tests](../plugins/plugin-oci-functions/templates/function/tests/test_handler.py) check directly.

The fixtures stay in the temporary project. The example does not store the event or contact Object Storage. To check what will actually ship, continue with the [image test](testing.md#test-the-built-image) and its [container diagram](architecture.md#what-the-image-test-proves).
