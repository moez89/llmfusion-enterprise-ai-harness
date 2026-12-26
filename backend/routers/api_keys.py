"""API key management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth import get_current_user, generate_api_key
from ..repositories.api_key_repo import ApiKeyRepository

router = APIRouter(prefix="/api/keys", tags=["api-keys"])

MAX_KEYS_PER_USER = 10


class CreateKeyRequest(BaseModel):
    name: str = "Default"

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty")
        return v[:100]


class RenameKeyRequest(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty")
        return v[:100]


def _serialize(key, raw_key: str | None = None) -> dict:
    d = {
        "id": key.id,
        "name": key.name,
        "key_prefix": key.key_prefix,
        "is_active": key.is_active,
        "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
        "created_at": key.created_at.isoformat() if key.created_at else None,
    }
    if raw_key:
        d["raw_key"] = raw_key  # returned ONCE on creation, never again
    return d


@router.get("")
async def list_keys(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ApiKeyRepository(db)
    keys = await repo.list_for_user(current_user.id)
    return [_serialize(k) for k in keys]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_key(
    request: CreateKeyRequest = CreateKeyRequest(),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApiKeyRepository(db)
    count = await repo.count_for_user(current_user.id)
    if count >= MAX_KEYS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum of {MAX_KEYS_PER_USER} API keys per user.",
        )
    raw_key, key_hash, key_prefix = generate_api_key()
    key = await repo.create(current_user.id, key_hash, key_prefix, name=request.name)
    await db.commit()
    return _serialize(key, raw_key=raw_key)


@router.put("/{key_id}")
async def rename_key(
    key_id: str,
    request: RenameKeyRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApiKeyRepository(db)
    key = await repo.rename(key_id, current_user.id, request.name)
    if key is None:
        raise HTTPException(status_code=404, detail="API key not found")
    await db.commit()
    return _serialize(key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(
    key_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApiKeyRepository(db)
    ok = await repo.revoke(key_id, current_user.id)
    if not ok:
        raise HTTPException(status_code=404, detail="API key not found")
    await db.commit()
