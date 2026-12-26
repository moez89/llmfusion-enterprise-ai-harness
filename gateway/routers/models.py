from fastapi import APIRouter, Depends

from ..auth import resolve_org
from ..config import SPEC_MODEL_IDS

router = APIRouter(prefix="/v1", tags=["models"], dependencies=[Depends(resolve_org)])


@router.get("/models")
async def list_models():
    return {
        "object": "list",
        "data": [{"id": mid, "object": "model", "owned_by": "llm-fusion"} for mid in SPEC_MODEL_IDS],
    }
