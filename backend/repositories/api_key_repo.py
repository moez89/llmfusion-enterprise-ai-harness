"""API key data access."""

from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..models.api_key import ApiKey


class ApiKeyRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: str, key_hash: str, key_prefix: str, name: str = "Default") -> ApiKey:
        key = ApiKey(user_id=user_id, key_hash=key_hash, key_prefix=key_prefix, name=name)
        self.db.add(key)
        await self.db.flush()
        return key

    async def list_for_user(self, user_id: str) -> list[ApiKey]:
        result = await self.db.execute(
            select(ApiKey).where(ApiKey.user_id == user_id, ApiKey.is_active == True)
            .order_by(ApiKey.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_id(self, key_id: str, user_id: str) -> ApiKey | None:
        result = await self.db.execute(
            select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_hash(self, key_hash: str) -> ApiKey | None:
        result = await self.db.execute(
            select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)
        )
        return result.scalar_one_or_none()

    async def revoke(self, key_id: str, user_id: str) -> bool:
        key = await self.get_by_id(key_id, user_id)
        if key is None:
            return False
        key.is_active = False
        await self.db.flush()
        return True

    async def rename(self, key_id: str, user_id: str, name: str) -> ApiKey | None:
        key = await self.get_by_id(key_id, user_id)
        if key is None:
            return None
        key.name = name
        await self.db.flush()
        return key

    async def touch(self, key_id: str) -> None:
        result = await self.db.execute(select(ApiKey).where(ApiKey.id == key_id))
        key = result.scalar_one_or_none()
        if key:
            key.last_used_at = datetime.now(timezone.utc)
            await self.db.flush()

    async def count_for_user(self, user_id: str) -> int:
        result = await self.db.execute(
            select(ApiKey).where(ApiKey.user_id == user_id, ApiKey.is_active == True)
        )
        return len(result.scalars().all())
