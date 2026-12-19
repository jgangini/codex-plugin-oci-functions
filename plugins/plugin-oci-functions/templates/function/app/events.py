import base64
from collections import Counter
import json


def decode_record(record):
    """Validate one Connector Hub record and expose key and value as bytes."""
    if not isinstance(record, dict):
        raise ValueError("Expected a Streaming record")
    for name in ("stream", "partition"):
        if not isinstance(record.get(name), str) or not record[name].strip():
            raise ValueError(f"Expected a nonblank {name}")
    for name in ("offset", "timestamp"):
        if type(record.get(name)) is not int or record[name] < 0:
            raise ValueError(f"Expected a nonnegative integer {name}")

    key = record.get("key")
    if key is not None:
        if not isinstance(key, str):
            raise ValueError("Expected a Base64 key")
        key = base64.b64decode(key, validate=True)
    value = record.get("value")
    if not isinstance(value, str) or not value:
        raise ValueError("Expected a Base64 value")
    return {**record, "key": key, "value": base64.b64decode(value, validate=True)}


def operation(value):
    """Recognize change messages without reflecting arbitrary payload fields."""
    try:
        message = json.loads(value.decode("utf-8"))
    except (ValueError, RecursionError):
        return "other"
    code = message.get("op_type") if isinstance(message, dict) else None
    return code if code in ("I", "U", "D") else "other"


def accept(event):
    """Acknowledge one OCI event or a complete batch of Streaming messages."""
    if isinstance(event, list):
        if not event:
            raise ValueError("Empty Streaming batch")
        counts = Counter(operation(decode_record(item)["value"]) for item in event)
        return {"status": "accepted", "records": len(event), "operations": dict(counts)}
    if not isinstance(event, dict) or not isinstance(event.get("eventID"), str):
        raise ValueError("Expected OCI eventID")
    if not event["eventID"].strip():
        raise ValueError("Empty eventID")
    return {"eventID": event["eventID"], "status": "accepted"}
