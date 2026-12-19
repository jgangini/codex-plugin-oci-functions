import base64
import io
import json
import os
from pathlib import Path

import pytest
from fdk import fixtures

from func import handler

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
BATCH = FIXTURES / "streaming_test_message.json"
SAMPLES = [pytest.param(BATCH, id="synthetic")]
if os.environ.get("OCI_STREAMING_TEST_FILE"):
    SAMPLES.append(pytest.param(Path(os.environ["OCI_STREAMING_TEST_FILE"]), id="reference"))


async def invoke(payload):
    call = await fixtures.setup_fn_call(handler, content=io.BytesIO(payload))
    content, status, _ = await call
    return status, content


@pytest.mark.asyncio
@pytest.mark.parametrize("name,event_id", [
    ("object-create.json", "example-create-1"),
    ("compute-launch.json", "example-launch-1"),
])
async def test_event_response(name, event_id):
    status, content = await invoke((FIXTURES / name).read_bytes())
    assert status == 200
    assert json.loads(content) == {"status": "accepted", "eventID": event_id}


@pytest.mark.asyncio
@pytest.mark.parametrize("sample", SAMPLES)
async def test_streaming_changes(sample):
    status, content = await invoke(sample.read_bytes())
    assert status == 200
    assert json.loads(content) == json.loads((FIXTURES / "streaming_expected.json").read_bytes())


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [bytes([255, 0]), b"[" * 2000 + b"]" * 2000, b"9" * 5000])
async def test_unclassified_message_without_key(value):
    record = json.loads(BATCH.read_bytes())[0]
    record.update(key=None, value=base64.b64encode(value).decode())
    status, content = await invoke(json.dumps([record]).encode())
    assert status == 200
    assert json.loads(content) == {"status": "accepted", "records": 1, "operations": {"other": 1}}


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", [b"{}", b'{"eventID":" "}', b"not-json", b"[]", b"[null]"])
async def test_invalid_event(payload):
    status, _ = await invoke(payload)
    assert status == 400


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", [
    {"key": "!bad"}, {"key": 17}, {"value": "%%%="}, {"value": None}, {"offset": -1},
    {"timestamp": True}, {"stream": ""}, {"partition": None},
])
async def test_bad_middle_record_rejects_batch(bad):
    records = json.loads(BATCH.read_bytes())
    records[1].update(bad)
    status, content = await invoke(json.dumps(records).encode())
    assert status == 400
    assert records[0]["value"] not in str(content)


@pytest.mark.asyncio
async def test_event_cannot_be_mixed_into_streaming_batch():
    records = json.loads(BATCH.read_bytes())
    records.append({"eventID": "example-create-1"})
    status, _ = await invoke(json.dumps(records).encode())
    assert status == 400
