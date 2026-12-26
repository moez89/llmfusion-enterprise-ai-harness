"""Cloudflare R2 (S3-compatible) async storage wrapper.

Used by the attachments router to persist uploaded files so they survive past
the chat send. R2's S3 API works with the same `aioboto3` client as AWS S3 —
the only difference is the custom `endpoint_url` per Cloudflare account.

If the R2 env vars aren't set, `is_enabled()` returns False and the
attachments router falls back to inline (tier-2) behavior. This keeps local
dev working without R2 credentials.

Public access is OFF on the bucket — the backend always reads server-side via
the S3 client. No CORS configuration needed because we don't do direct browser
uploads at this tier.
"""

from __future__ import annotations

import os
from typing import AsyncIterator

import aioboto3
from botocore.config import Config

_session: aioboto3.Session | None = None


def _env() -> dict[str, str | None]:
    return {
        "account_id": os.getenv("R2_ACCOUNT_ID"),
        "access_key_id": os.getenv("R2_ACCESS_KEY_ID"),
        "secret_access_key": os.getenv("R2_SECRET_ACCESS_KEY"),
        "bucket": os.getenv("R2_BUCKET"),
        "endpoint": os.getenv("R2_ENDPOINT"),
    }


def is_enabled() -> bool:
    """True iff all required R2 env vars are present."""
    e = _env()
    return all([e["access_key_id"], e["secret_access_key"], e["bucket"], e["endpoint"]])


def bucket() -> str:
    return os.environ["R2_BUCKET"]


def _client():
    """Return an aioboto3 S3 client context manager scoped to the R2 endpoint."""
    global _session
    if _session is None:
        _session = aioboto3.Session()
    e = _env()
    # `auto` region is what Cloudflare's docs recommend for R2.
    return _session.client(
        "s3",
        endpoint_url=e["endpoint"],
        aws_access_key_id=e["access_key_id"],
        aws_secret_access_key=e["secret_access_key"],
        region_name="auto",
        config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
    )


async def put_object(key: str, data: bytes, content_type: str) -> None:
    async with _client() as s3:
        await s3.put_object(Bucket=bucket(), Key=key, Body=data, ContentType=content_type)


async def get_object(key: str) -> bytes:
    async with _client() as s3:
        resp = await s3.get_object(Bucket=bucket(), Key=key)
        async with resp["Body"] as stream:
            return await stream.read()


async def delete_object(key: str) -> None:
    async with _client() as s3:
        await s3.delete_object(Bucket=bucket(), Key=key)
