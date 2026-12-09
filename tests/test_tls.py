import subprocess
import sys

# Stresses `wrap_bio()` on the default async client's shared SSL context from many threads, as AnyIO does
# during concurrent TLS setup. truststore<=0.10.4 configured the context without a lock, which aborts the
# interpreter natively, so the stress runs in a subprocess. See sethmlarson/truststore#221.
_STRESS = """
import ssl
import threading

from inola_sdk import AsyncInolaClient

ctx = AsyncInolaClient(api_key="test")._http_client._transport._pool._ssl_context


def worker():
    for _ in range(300):
        ctx.wrap_bio(ssl.MemoryBIO(), ssl.MemoryBIO(), server_hostname="api.inola.ai")


threads = [threading.Thread(target=worker) for _ in range(16)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
"""


def test_default_async_ssl_context_survives_concurrent_wrap_bio() -> None:
    for _ in range(3):
        result = subprocess.run(  # noqa: S603 - Fixed interpreter and test-owned script.
            [sys.executable, "-X", "faulthandler", "-c", _STRESS], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr

