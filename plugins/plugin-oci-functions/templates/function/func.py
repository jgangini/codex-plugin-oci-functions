import json

from fdk import response

from app.events import accept


def handler(ctx, data=None):
    try:
        result = accept(json.loads(data.getvalue()) if data else None)
    except (ValueError, RecursionError):
        return response.Response(ctx, status_code=400, response_data="Invalid event")
    return response.Response(ctx, response_data=json.dumps(result),
                             headers={"Content-Type": "application/json"})
