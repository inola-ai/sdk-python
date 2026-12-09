"""`error.code` and the limit details of a 429, as the gateway returns them."""

import httpx2

from inola_sdk._core.errors import InolaBadRequestError, InolaRateLimitError, api_error

LIMITED = {
    "error": {
        "code": "rate_limited",
        "message": "Free plan limit reached: 60 requests/min for decision.",
        "limit": {"name": "requests_per_minute", "value": 60, "unit": "requests", "window": "1m", "model": "decision", "reset_at": "2026-11-09T12:00:03Z"},
        "plan": "free",
        "upgrade": {"plan": "pro", "value": 600, "url": "https://console.inola.ai/billing"},
    }
}


def test_code_is_read_from_the_error_body() -> None:
    error = api_error(400, {"error": {"code": "invalid_request", "message": "bad"}}, httpx2.Headers())
    assert isinstance(error, InolaBadRequestError)
    assert error.code == "invalid_request"


def test_code_is_none_without_an_error_object() -> None:
    assert api_error(400, {"message": "bad"}, httpx2.Headers()).code is None
    assert api_error(502, "upstream down", httpx2.Headers()).code is None


def test_rate_limit_details() -> None:
    error = api_error(429, LIMITED, httpx2.Headers({"retry-after": "3"}))
    assert isinstance(error, InolaRateLimitError)
    assert error.code == "rate_limited"
    assert error.limit == LIMITED["error"]["limit"]
    assert error.plan == "free"
    assert error.upgrade == LIMITED["error"]["upgrade"]
    assert error.retry_after_ms == 3000


def test_rate_limit_without_details() -> None:
    error = api_error(429, {"error": {"message": "slow down"}}, httpx2.Headers())
    assert isinstance(error, InolaRateLimitError)
    assert (error.limit, error.plan, error.upgrade) == (None, None, None)
