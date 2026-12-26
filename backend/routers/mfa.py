"""MFA endpoints: setup, verify, disable, status, and login challenge."""

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import (
    get_current_user,
    decode_mfa_challenge_token,
)
from ..database import get_db
from ..mfa import (
    encrypt_secret,
    decrypt_secret,
    generate_totp_secret,
    generate_provisioning_uri,
    generate_qr_data_uri,
    verify_totp,
    generate_backup_codes,
    hash_backup_code,
    verify_and_consume_backup_code,
)
from ..repositories.user_repo import UserRepository
from ..auth_cookies import set_auth_cookies

router = APIRouter(prefix="/api/auth/mfa", tags=["mfa"])


class MfaCodeRequest(BaseModel):
    code: str


class MfaLoginRequest(BaseModel):
    mfa_token: str
    code: str




@router.post("/setup")
async def mfa_setup(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.mfa_enabled:
        raise HTTPException(status_code=400, detail="MFA is already enabled")

    secret = generate_totp_secret()
    uri = generate_provisioning_uri(secret, current_user.email)
    qr = generate_qr_data_uri(uri)

    repo = UserRepository(db)
    await repo.set_mfa_secret(current_user.id, encrypt_secret(secret))

    return {"secret": secret, "provisioning_uri": uri, "qr_data_uri": qr}


@router.post("/verify-setup")
async def mfa_verify_setup(
    body: MfaCodeRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.mfa_enabled:
        raise HTTPException(status_code=400, detail="MFA is already enabled")
    if not current_user.mfa_secret_enc:
        raise HTTPException(status_code=400, detail="Call /setup first")

    secret = decrypt_secret(current_user.mfa_secret_enc)
    if not verify_totp(secret, body.code):
        raise HTTPException(status_code=400, detail="Invalid code")

    codes = generate_backup_codes()
    hashes = json.dumps([hash_backup_code(c) for c in codes])

    repo = UserRepository(db)
    await repo.enable_mfa(current_user.id, hashes)

    return {"success": True, "backup_codes": codes}


@router.get("/status")
async def mfa_status(current_user=Depends(get_current_user)):
    remaining = 0
    if current_user.mfa_backup_codes_hash:
        remaining = len(json.loads(current_user.mfa_backup_codes_hash))
    return {"mfa_enabled": current_user.mfa_enabled, "backup_codes_remaining": remaining}


@router.post("/disable")
async def mfa_disable(
    body: MfaCodeRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.mfa_enabled:
        raise HTTPException(status_code=400, detail="MFA is not enabled")

    secret = decrypt_secret(current_user.mfa_secret_enc)
    valid = verify_totp(secret, body.code)
    if not valid:
        matched, _ = verify_and_consume_backup_code(
            current_user.mfa_backup_codes_hash, body.code
        )
        valid = matched

    if not valid:
        raise HTTPException(status_code=400, detail="Invalid code")

    repo = UserRepository(db)
    await repo.disable_mfa(current_user.id)
    return {"ok": True}


@router.post("/verify")
async def mfa_verify_login(
    body: MfaLoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user_id = decode_mfa_challenge_token(body.mfa_token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired MFA token")

    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user or not user.is_active or not user.mfa_enabled:
        raise HTTPException(status_code=401, detail="Invalid MFA token")

    secret = decrypt_secret(user.mfa_secret_enc)
    valid = verify_totp(secret, body.code)

    if not valid:
        matched, updated = verify_and_consume_backup_code(
            user.mfa_backup_codes_hash, body.code
        )
        if matched:
            valid = True
            await repo.update_backup_codes(user.id, updated)

    if not valid:
        await asyncio.sleep(1)
        raise HTTPException(status_code=401, detail="Invalid MFA code")

    access_token, refresh_token = set_auth_cookies(response, user.id)

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "email_verified": user.email_verified,
        "default_council_id": user.default_council_id,
        "referral_code": user.referral_code,
        "mfa_enabled": user.mfa_enabled,
        "has_password": user.password_hash is not None,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }
