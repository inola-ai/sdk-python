"""Check an installed SDK distribution."""

# ruff: noqa: INP001 - Standalone CI script.

import asyncio
import sys
from importlib.metadata import version

import inola_sdk
from inola_sdk import AsyncInolaClient, InolaClient


async def main() -> None:
    """Check the installed version and initialize both clients."""
    if version("inola-sdk") != sys.argv[1]:
        raise RuntimeError("Installed distribution version does not match the release")
    if inola_sdk.__version__ != sys.argv[1]:
        raise RuntimeError("Exported SDK version does not match the release")
    with InolaClient(api_key="release-smoke-test"):
        pass
    async with AsyncInolaClient(api_key="release-smoke-test"):
        pass


if __name__ == "__main__":
    asyncio.run(main())
