def accept(event):
    """Validate a single OCI event and return its correlation identifier."""
    if not isinstance(event, dict) or not isinstance(event.get("eventID"), str):
        raise ValueError("Expected OCI eventID")
    if not event["eventID"].strip():
        raise ValueError("Empty eventID")
    return {"eventID": event["eventID"], "status": "accepted"}
