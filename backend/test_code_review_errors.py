"""Sanity tests for user-facing error sanitization in the code-review flow.

Guards the regression fixed after PR #96: run failures must persist (and
surface over SSE / list / detail) a *user-safe* message, never the raw
internal exception string (provider SDK errors, DB messages, hostnames).

Run from the project root:  python -m backend.test_code_review_errors
No pytest required — plain asserts, exits non-zero on failure.
"""

import httpx
from fastapi import HTTPException

from .routers.code_review import _user_safe_error
from .llm_client import ProviderBadResponse

_GENERIC = "The review failed. Please try again."
_TRANSIENT = "A model provider was temporarily unavailable. Please try again."


def test_4xx_detail_passes_through():
    # Author-written 4xx details are actionable and safe to show verbatim.
    exc = HTTPException(status_code=402, detail="Insufficient credits. Please top up.")
    assert _user_safe_error(exc) == "Insufficient credits. Please top up."
    print("✓ 4xx detail passes through")


def test_5xx_stays_generic():
    exc = HTTPException(status_code=500, detail="internal: council resolver blew up")
    out = _user_safe_error(exc)
    assert out == _GENERIC, out
    assert "council resolver" not in out
    print("✓ 5xx HTTPException stays generic")


def test_arbitrary_internal_exception_never_leaks():
    # A stand-in for a provider SDK / DB error carrying sensitive internals.
    sensitive = (
        "BadRequestError: output_config.format.schema rejected at "
        "https://internal-router.prod.svc:8443 for user pg_conn=secret"
    )
    for exc in (
        ValueError(sensitive),
        RuntimeError(sensitive),
        Exception(sensitive),
    ):
        out = _user_safe_error(exc)
        assert out == _GENERIC, out
        # The core security property: no fragment of the raw text escapes.
        assert "internal-router" not in out
        assert "pg_conn" not in out
        assert "schema" not in out
    print("✓ arbitrary internal exceptions never leak raw text")


def test_transient_provider_errors_get_retry_hint():
    class _FakeAPITimeoutError(Exception):
        pass
    _FakeAPITimeoutError.__name__ = "APITimeoutError"

    transient_cases = [
        httpx.TimeoutException("read timed out on https://internal:8443"),
        httpx.ConnectError("connection reset by peer"),
        ProviderBadResponse("non-JSON 2xx body from openrouter: <html>...</html>"),
        _FakeAPITimeoutError("anthropic timed out"),
    ]
    for exc in transient_cases:
        out = _user_safe_error(exc)
        assert out == _TRANSIENT, (type(exc).__name__, out)
        # Still no raw internals in the hint.
        assert "internal" not in out
        assert "openrouter" not in out
    print("✓ transient provider errors get a safe retry hint")


def test_retryable_status_error_is_transient_not_generic():
    # A 503 wrapped as httpx.HTTPStatusError should read as transient.
    req = httpx.Request("POST", "https://provider.example/v1/chat")
    resp = httpx.Response(503, request=req)
    exc = httpx.HTTPStatusError("service unavailable", request=req, response=resp)
    assert _user_safe_error(exc) == _TRANSIENT
    print("✓ 503 status error classified as transient")


if __name__ == "__main__":
    test_4xx_detail_passes_through()
    test_5xx_stays_generic()
    test_arbitrary_internal_exception_never_leaks()
    test_transient_provider_errors_get_retry_hint()
    test_retryable_status_error_is_transient_not_generic()
    print("\nAll code-review error-sanitization tests passed.")
