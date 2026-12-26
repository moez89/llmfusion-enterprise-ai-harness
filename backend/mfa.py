"""MFA helpers: TOTP generation/verification, Fernet encryption, backup codes."""

import base64
import hashlib
import io
import json
import secrets
import string
from typing import Optional

import pyotp
import qrcode

from .config import MFA_ENCRYPTION_KEY

_fernet = None
if MFA_ENCRYPTION_KEY:
    from cryptography.fernet import Fernet
    _fernet = Fernet(MFA_ENCRYPTION_KEY.encode())


def _require_fernet():
    if _fernet is None:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MFA is not configured on this server",
        )
    return _fernet


def encrypt_secret(plain: str) -> str:
    f = _require_fernet()
    return f.encrypt(plain.encode()).decode()


def decrypt_secret(enc: str) -> str:
    f = _require_fernet()
    return f.decrypt(enc.encode()).decode()


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def generate_provisioning_uri(secret: str, email: str) -> str:
    uri = pyotp.TOTP(secret).provisioning_uri(
        name=email, issuer_name="LLM Fusion"
    )
    return uri + "&image=https%3A%2F%2Fllmfusion.app%2Ffavicon.png"


def generate_qr_data_uri(provisioning_uri: str) -> str:
    img = qrcode.make(provisioning_uri, box_size=6, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"


def verify_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def generate_backup_codes(count: int = 8) -> list[str]:
    chars = string.ascii_uppercase + string.digits
    codes = []
    for _ in range(count):
        raw = "".join(secrets.choice(chars) for _ in range(8))
        codes.append(f"{raw[:4]}-{raw[4:]}")
    return codes


def hash_backup_code(code: str) -> str:
    normalized = code.upper().replace("-", "")
    return hashlib.sha256(normalized.encode()).hexdigest()


def verify_and_consume_backup_code(
    stored_hashes_json: Optional[str], code: str
) -> tuple[bool, Optional[str]]:
    if not stored_hashes_json:
        return False, None
    hashes: list[str] = json.loads(stored_hashes_json)
    code_hash = hash_backup_code(code)
    if code_hash in hashes:
        hashes.remove(code_hash)
        return True, json.dumps(hashes)
    return False, None
