"""User data access layer."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, join
from ..models.user import User
from ..models.api_key import ApiKey


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, email: str, password_hash: str | None = None, display_name: str | None = None, email_verified: bool = False) -> User:
        user = User(email=email, password_hash=password_hash, display_name=display_name, email_verified=email_verified)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def get_by_id(self, user_id: str) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_api_key_hash(self, key_hash: str) -> User | None:
        stmt = (
            select(User)
            .join(ApiKey, ApiKey.user_id == User.id)
            .where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def update_display_name(self, user_id: str, display_name: str) -> User | None:
        user = await self.get_by_id(user_id)
        if user:
            user.display_name = display_name
            await self.db.flush()
        return user

    async def mark_email_verified(self, user_id: str) -> User | None:
        user = await self.get_by_id(user_id)
        if user and not user.email_verified:
            user.email_verified = True
            await self.db.flush()
        return user

    async def set_default_council(self, user_id: str, council_id: str | None) -> User | None:
        user = await self.get_by_id(user_id)
        if user:
            user.default_council_id = council_id
            await self.db.flush()
        return user

    # ─── Referrals ──────────────────────────────────────────────────────────────

    async def get_by_referral_code(self, code: str) -> User | None:
        result = await self.db.execute(select(User).where(User.referral_code == code))
        return result.scalar_one_or_none()

    async def assign_referral_code(self, user: User) -> str:
        """Generate and persist a unique referral code for the user (idempotent)."""
        from ..referrals import generate_referral_code

        if user.referral_code:
            return user.referral_code
        for _ in range(10):
            code = generate_referral_code()
            if await self.get_by_referral_code(code) is None:
                user.referral_code = code
                await self.db.flush()
                return code
        raise RuntimeError("Could not generate a unique referral code")

    async def set_referred_by(self, user: User, referrer_user_id: str) -> None:
        user.referred_by_user_id = referrer_user_id
        await self.db.flush()

    async def set_pending_referral(self, user_id: str, referral_code: str) -> None:
        """Store a referral code for later attribution (P2-17: deferred to email verification)."""
        user = await self.get_by_id(user_id)
        if user:
            user.pending_referral_code = referral_code.strip().upper()
            await self.db.flush()

    async def consume_pending_referral(self, user_id: str) -> str | None:
        """Return and clear the pending referral code (idempotent)."""
        user = await self.get_by_id(user_id)
        if user and user.pending_referral_code:
            code = user.pending_referral_code
            user.pending_referral_code = None
            await self.db.flush()
            return code
        return None

    # ─── MFA ───────────────────────────────────────────────────────────────────

    async def set_mfa_secret(self, user_id: str, secret_enc: str) -> None:
        user = await self.get_by_id(user_id)
        if user:
            user.mfa_secret_enc = secret_enc
            await self.db.flush()

    async def enable_mfa(self, user_id: str, backup_codes_json: str) -> None:
        user = await self.get_by_id(user_id)
        if user:
            user.mfa_enabled = True
            user.mfa_backup_codes_hash = backup_codes_json
            await self.db.flush()

    async def disable_mfa(self, user_id: str) -> None:
        user = await self.get_by_id(user_id)
        if user:
            user.mfa_enabled = False
            user.mfa_secret_enc = None
            user.mfa_backup_codes_hash = None
            await self.db.flush()

    async def update_backup_codes(self, user_id: str, backup_codes_json: str) -> None:
        user = await self.get_by_id(user_id)
        if user:
            user.mfa_backup_codes_hash = backup_codes_json
            await self.db.flush()
