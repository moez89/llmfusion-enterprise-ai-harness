"""Referral data access: recording verified referred signups and counting them."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from ..models.referral import Referral


class ReferralRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def exists_for_referred(self, referred_user_id: str) -> bool:
        result = await self.db.execute(
            select(Referral.id).where(Referral.referred_user_id == referred_user_id)
        )
        return result.scalar_one_or_none() is not None

    async def create(self, referrer_user_id: str, referred_user_id: str) -> Referral:
        ref = Referral(referrer_user_id=referrer_user_id, referred_user_id=referred_user_id)
        self.db.add(ref)
        await self.db.flush()
        return ref

    async def count_for_referrer(self, referrer_user_id: str) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(Referral)
            .where(Referral.referrer_user_id == referrer_user_id)
        )
        return int(result.scalar() or 0)
