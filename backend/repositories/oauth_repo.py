"""OAuth account data access layer."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..models.oauth_account import OAuthAccount


class OAuthRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_provider_user_id(self, provider: str, provider_user_id: str) -> OAuthAccount | None:
        result = await self.db.execute(
            select(OAuthAccount).where(
                OAuthAccount.provider == provider,
                OAuthAccount.provider_user_id == provider_user_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
    ) -> OAuthAccount:
        account = OAuthAccount(
            user_id=user_id,
            provider=provider,
            provider_user_id=provider_user_id,
            provider_email=provider_email,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        self.db.add(account)
        await self.db.flush()
        return account
