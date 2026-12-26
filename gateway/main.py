from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import validate_secrets
from .errors import GatewayError, gateway_error_handler
from .routers.admin import router as admin_router
from .routers.admin_ui import router as admin_ui_router
from .routers.chat import router as chat_router
from .routers.models import router as models_router


def require_valid_secrets() -> None:
    """Fail closed: the standalone gateway refuses to serve without secrets."""
    problems = validate_secrets()
    if problems:
        raise RuntimeError(
            "LLM Fusion gateway secret configuration invalid: "
            + "; ".join(problems)
            + " (export FUSION_ALLOW_DEV_SECRETS=1 for local dev only)"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    require_valid_secrets()
    yield


app = FastAPI(title="LLM Fusion Gateway", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(GatewayError, gateway_error_handler)
app.include_router(models_router)
app.include_router(chat_router)
app.include_router(admin_router)
app.include_router(admin_ui_router)
