import asyncio
import io
import sys
from pathlib import Path

from fdk import fixtures

from func import handler


async def main():
    call = await fixtures.setup_fn_call(handler, content=io.BytesIO(Path(sys.argv[1]).read_bytes()))
    content, status, _ = await call
    print(content.decode() if isinstance(content, bytes) else content)
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
