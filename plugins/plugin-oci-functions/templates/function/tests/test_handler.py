import io
import json
from pathlib import Path

import pytest
from fdk import fixtures

from func import handler


@pytest.mark.asyncio
@pytest.mark.parametrize("valid", [True, False])
async def test_event_response(valid):
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "object-create.json"
    payload = fixture.read_bytes() if valid else b"{}"
    call = await fixtures.setup_fn_call(handler, content=io.BytesIO(payload))
    content, status, _ = await call
    if valid:
        assert status == 200
        assert json.loads(content) == {"status": "accepted", "eventID": "example-create-1"}
    else:
        assert status == 400
