"""FastAPI application entry point."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html

STATIC_DIR = Path(__file__).parent / "static"
FAVICON_SVG = STATIC_DIR / "favicon.svg"
FAVICON_PNG = STATIC_DIR / "favicon.png"

from .config import (
    ALLOWED_ORIGINS, SENTRY_DSN, SENTRY_ENVIRONMENT, SENTRY_TRACES_SAMPLE_RATE,
)
from .database import create_tables, AsyncSessionLocal


def _local_test_run() -> bool:
    """True when this process is a pytest run on a developer machine.

    The local `.env` carries the production SENTRY_DSN, and the conformance
    suite deliberately exercises the fail-closed NER paths — without this
    gate every expected test failure was being reported to Sentry as a
    production error (server_name YardiUser1-RSPL, url http://test).
    """
    import sys
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    return "pytest" in " ".join(sys.argv)


# Initialise Sentry before importing routers so its middleware can capture
# errors from lifespan startup as well as request handlers.
if SENTRY_DSN and not _local_test_run():
    import sentry_sdk
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,  # never ship raw request bodies / cookies
    )
from .routers import (
    auth as auth_router,
    oauth as oauth_router,
    mfa as mfa_router,
    conversations as conversations_router,
    councils as councils_router,
    webhooks as webhooks_router,
    api_keys as api_keys_router,
    external_api as external_api_router,
    referrals as referrals_router,
    benchmarks as benchmarks_router,
    admin_updates as admin_updates_router,
    admin_dashboard as admin_dashboard_router,
    support as support_router,
    attachments as attachments_router,
    code_review as code_review_router,
    github as github_router,
    folders as folders_router,
    fusion_proxy as fusion_proxy_router,
    fusion_admin_proxy as fusion_admin_proxy_router,
)
from .mcp.server import router as mcp_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    async with AsyncSessionLocal() as db:
        from .seeds import seed_all
        await seed_all(db)
        # Sweep code reviews left in `running` by a previous worker crash —
        # the background task is gone, so flip them to `failed` with a
        # clear reason instead of leaving them spinning forever in the UI.
        from sqlalchemy import text
        await db.execute(text(
            "UPDATE code_reviews "
            "SET status='failed', error_message='Server restarted mid-review' "
            "WHERE status='running'"
        ))
        await db.commit()
    yield


# Disable the built-in docs routes so we can re-add them below pointing at the
# LLM Fusion favicon instead of the default FastAPI icon.
app = FastAPI(
    title="LLM Fusion API",
    version="0.2.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    # Enumerate methods explicitly rather than "*". With allow_credentials=True
    # the wildcard is echoed per-request, and some edge proxies/CDNs in front of
    # the API drop the preflight for non-simple verbs (PATCH/PUT/DELETE) unless
    # the exact method is advertised — which surfaced as ticket writes failing
    # with a bare "Couldn't reach the server" (fetch rejected at the CORS layer)
    # while GETs went through. Listing them keeps preflights unambiguous.
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(oauth_router.router)
app.include_router(mfa_router.router)
app.include_router(conversations_router.router)
app.include_router(councils_router.router)
app.include_router(webhooks_router.router)
app.include_router(api_keys_router.router)
app.include_router(external_api_router.router)
app.include_router(referrals_router.router)
app.include_router(benchmarks_router.router)
app.include_router(admin_updates_router.router)
app.include_router(admin_dashboard_router.router)
app.include_router(support_router.router)
app.include_router(attachments_router.router)
app.include_router(code_review_router.router)
app.include_router(github_router.router)
app.include_router(folders_router.router)
app.include_router(fusion_proxy_router.router)
app.include_router(fusion_admin_proxy_router.router)
app.include_router(mcp_router)

# --- LLM Fusion gateway surface -------------------------------------------
# The enterprise gateway (OpenAI-compatible /v1 + anonymization engine +
# council specs + admin) ships on the SAME service as the consumer API.
# LLM Fusion gateway; there is no second
# Railway service. The gateway is self-protecting: every route requires the
# FUSION_GATEWAY_KEY bearer, and with the key unset it answers 500 on the
# gateway routes only — the consumer API is unaffected.
#
# Secrets are checked fail-closed here, but the consumer API must never crash
# because Fusion secrets are absent: on a problem we skip the mount and log a
# loud error instead (F5).
import logging as _logging

from gateway.config import validate_secrets as _validate_fusion_secrets
from gateway.errors import GatewayError, gateway_error_handler
from gateway.routers.chat import router as fusion_chat_router
from gateway.routers.models import router as fusion_models_router

_fusion_problems = _validate_fusion_secrets()
if _fusion_problems:
    _logging.getLogger("fusion.gateway").error(
        "LLM Fusion /v1 routers NOT mounted — secret configuration invalid: %s "
        "(export FUSION_ALLOW_DEV_SECRETS=1 for local dev only). "
        "The consumer API is unaffected.",
        "; ".join(_fusion_problems),
    )
else:
    app.add_exception_handler(GatewayError, gateway_error_handler)
    app.include_router(fusion_models_router)
    app.include_router(fusion_chat_router)

# NOTE: the raw gateway admin router (/v1/admin/*) is intentionally NOT mounted
# on the consumer service (F17). It is protected by a single static gateway key;
# operators reach the same functionality through the session-gated proxy at
# /api/fusion/admin/* (backend/routers/fusion_admin_proxy.py), which forwards
# in-process to the standalone gateway app where admin IS mounted.
#
# NOTE: the paste-key bootstrap console (/fusion-admin, gateway.routers.admin_ui)
# is intentionally NOT mounted on the consumer service. Production operators use
# the session-gated React console at /app/fusion-admin (ADMIN_EMAILS + server-side
# gateway key, see backend/routers/fusion_admin_proxy.py). The bootstrap page is
# mounted only on gateway.main for standalone compose/LibreChat stacks that have
# no consumer backend to provide session auth.

# Serve support-guide screenshots (and any other static assets we add later)
# from /static/. The frontend SupportMessage resolves [[guide:<id>]] markers
# to images under /static/support/<id>.png.
SUPPORT_STATIC_DIR = STATIC_DIR / "support"
SUPPORT_STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/favicon.svg", include_in_schema=False)
async def favicon_svg():
    return FileResponse(FAVICON_SVG, media_type="image/svg+xml")


@app.get("/favicon.png", include_in_schema=False)
async def favicon_png():
    return FileResponse(FAVICON_PNG, media_type="image/png")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon_ico():
    # Browsers request /favicon.ico by default; serve the PNG logo for it.
    return FileResponse(FAVICON_PNG, media_type="image/png")


@app.get("/docs", include_in_schema=False)
async def swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} — Swagger UI",
        swagger_favicon_url="/favicon.svg",
    )


@app.get("/redoc", include_in_schema=False)
async def redoc_html():
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} — ReDoc",
        redoc_favicon_url="/favicon.svg",
    )


@app.get("/")
async def root():
    return {"status": "ok", "service": "LLM Fusion API", "version": "0.2.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
