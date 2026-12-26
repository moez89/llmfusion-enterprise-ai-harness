"""Attachment upload + extraction.

Tier-3: when R2 is configured (R2_* env vars set), uploaded files are
persisted to Cloudflare R2 and an `Attachment` row is created. The endpoint
returns a stable `id` that the client sends back with the next message; the
backend resolves it server-side (text → splice into prompt; image → fetch +
base64 → multimodal `content` part). This way attachments survive past the
send and re-render when a saved conversation is reopened or exported.

Fallback: when R2 isn't configured (typical local dev), the endpoint behaves
exactly like the tier-1/2 version — returns inline `text` for text/PDF or a
`data_url` for images, with no `id`. The client still works.

Both shapes are tagged with `kind`: `"text"` or `"image"`.
"""

import base64
import re
import uuid
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user
from ..database import get_db
from ..models.attachment import Attachment
from ..storage import r2

router = APIRouter(prefix="/api/attachments", tags=["attachments"])

# Hard limits — generous enough for real documents, small enough to keep
# fan-out costs bounded. The per-plan token budget is enforced separately in
# usage.authorize_query, this is just a safety net before we even read the file.
MAX_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_EXTRACTED_CHARS = 200_000  # ~50k tokens worst case

TEXT_EXTS = {".txt", ".md", ".markdown", ".csv", ".json", ".yml", ".yaml", ".html", ".htm", ".xml", ".log"}
PDF_EXTS = {".pdf"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
IMAGE_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def _suffix(name: str) -> str:
    i = name.rfind(".")
    return name[i:].lower() if i >= 0 else ""


def _safe_keyname(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._") or "file"
    return cleaned[:120]


def _extract_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {e}")
    out: list[str] = []
    total = 0
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if not text:
            continue
        out.append(text)
        total += len(text)
        if total >= MAX_EXTRACTED_CHARS:
            break
    return "\n\n".join(out)


def _extract_text(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


@router.post("")
async def upload_attachment(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filename = file.filename or "attachment"
    suffix = _suffix(filename)

    if suffix not in TEXT_EXTS and suffix not in PDF_EXTS and suffix not in IMAGE_EXTS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type: {suffix or '(none)'}. "
                   f"Accepted: PDF, MD, TXT, common image formats (PNG/JPEG/WEBP/GIF), "
                   f"and other plain-text formats.",
        )

    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large: {len(data) // 1024} KB (limit {MAX_BYTES // 1024} KB).",
        )

    # Determine kind + (for text/PDF) extracted text up front. Image extraction
    # is just "remember the MIME"; the binary stays in R2 (or inline).
    if suffix in IMAGE_EXTS:
        kind = "image"
        mime = IMAGE_MIME[suffix]
        extracted_text: str | None = None
        text_truncated = False
    else:
        kind = "pdf" if suffix in PDF_EXTS else "text"
        mime = "application/pdf" if suffix in PDF_EXTS else "text/plain; charset=utf-8"
        text = (_extract_pdf(data) if kind == "pdf" else _extract_text(data)).strip()
        if not text:
            raise HTTPException(
                status_code=422,
                detail="No extractable text found in the file. Scanned PDFs need OCR (not supported).",
            )
        text_truncated = len(text) > MAX_EXTRACTED_CHARS
        if text_truncated:
            text = text[:MAX_EXTRACTED_CHARS]
        extracted_text = text

    # Persist if R2 is configured; otherwise return the inline tier-2 shape so
    # local dev keeps working without credentials.
    if r2.is_enabled():
        att_id = str(uuid.uuid4())
        r2_key = f"u/{current_user.id}/{att_id}/{_safe_keyname(filename)}"
        await r2.put_object(r2_key, data, mime)
        row = Attachment(
            id=att_id,
            user_id=current_user.id,
            filename=filename,
            mime_type=mime,
            size_bytes=len(data),
            kind=kind,
            r2_key=r2_key,
            extracted_text=extracted_text,
            text_truncated=text_truncated,
        )
        db.add(row)
        await db.flush()
        resp: dict = {
            "id": row.id,
            "filename": filename,
            "kind": kind,
            "mime_type": mime,
            "size_bytes": len(data),
        }
        if kind in ("text", "pdf"):
            resp["char_count"] = len(extracted_text or "")
            resp["truncated"] = text_truncated
        return resp

    # Inline fallback (no R2): same shape as the tier-2 endpoint.
    if kind == "image":
        b64 = base64.b64encode(data).decode("ascii")
        return {
            "filename": filename,
            "kind": "image",
            "mime_type": mime,
            "size_bytes": len(data),
            "data_url": f"data:{mime};base64,{b64}",
        }
    return {
        "filename": filename,
        "kind": kind,
        "text": extracted_text,
        "char_count": len(extracted_text or ""),
        "truncated": text_truncated,
    }


@router.delete("/{attachment_id}", status_code=204)
async def delete_attachment(
    attachment_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Attachment).where(
            Attachment.id == attachment_id,
            Attachment.user_id == current_user.id,
            Attachment.deleted_at.is_(None),
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Attachment not found")

    from datetime import datetime, timezone
    row.deleted_at = datetime.now(timezone.utc)
    # Best-effort R2 delete. If it fails the bucket's lifecycle sweep still
    # cleans up; either way the row is marked deleted.
    if r2.is_enabled():
        try:
            await r2.delete_object(row.r2_key)
        except Exception:
            pass
    return None
