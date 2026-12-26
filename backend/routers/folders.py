"""Folder CRUD for organising conversations.

Simple, name-only folders (a conversation belongs to at most one). The number a
user may create is capped (config.DEFAULT_FOLDER_LIMIT). Deleting a folder
unfiles its conversations (ON DELETE SET NULL) — it never deletes chats.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth import get_current_user
from ..models.folder import Folder
from ..models.conversation import Conversation
from ..config import DEFAULT_FOLDER_LIMIT

router = APIRouter(prefix="/api/folders", tags=["folders"])


class FolderCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Folder name cannot be empty")
        if len(v) > 100:
            raise ValueError("Folder name must be 100 characters or less")
        return v


class FolderUpdate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Folder name cannot be empty")
        if len(v) > 100:
            raise ValueError("Folder name must be 100 characters or less")
        return v


async def folder_limit_for(db: AsyncSession, user_id: str) -> int:
    """The folder cap — one limit for everyone under pure PAYG."""
    return DEFAULT_FOLDER_LIMIT


def _to_response(folder: Folder, conversation_count: int = 0) -> dict:
    return {
        "id": folder.id,
        "name": folder.name,
        "conversation_count": conversation_count,
        "created_at": folder.created_at.isoformat() if folder.created_at else None,
    }


@router.get("")
async def list_folders(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    count_sub = (
        select(Conversation.folder_id, func.count(Conversation.id).label("n"))
        .where(Conversation.user_id == current_user.id)
        .group_by(Conversation.folder_id)
        .subquery()
    )
    stmt = (
        select(Folder, count_sub.c.n)
        .outerjoin(count_sub, Folder.id == count_sub.c.folder_id)
        .where(Folder.user_id == current_user.id)
        .order_by(Folder.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    folders = [_to_response(f, n or 0) for f, n in rows]
    return {"folders": folders, "limit": await folder_limit_for(db, current_user.id)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_folder(body: FolderCreate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    limit = await folder_limit_for(db, current_user.id)
    count = (await db.execute(
        select(func.count(Folder.id)).where(Folder.user_id == current_user.id)
    )).scalar_one()
    if count >= limit:
        raise HTTPException(
            status_code=400,
            detail=f"You've reached your plan's limit of {limit} folders. Upgrade for more.",
        )
    folder = Folder(user_id=current_user.id, name=body.name)
    db.add(folder)
    await db.flush()
    await db.refresh(folder)
    return _to_response(folder, 0)


@router.patch("/{folder_id}")
async def rename_folder(folder_id: str, body: FolderUpdate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    folder = (await db.execute(
        select(Folder).where(Folder.id == folder_id, Folder.user_id == current_user.id)
    )).scalar_one_or_none()
    if folder is None:
        raise HTTPException(status_code=404, detail="Folder not found")
    folder.name = body.name
    await db.flush()
    return _to_response(folder)


@router.delete("/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_folder(folder_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    folder = (await db.execute(
        select(Folder).where(Folder.id == folder_id, Folder.user_id == current_user.id)
    )).scalar_one_or_none()
    if folder is None:
        raise HTTPException(status_code=404, detail="Folder not found")
    # Unfile this folder's conversations, then delete the folder (chats are kept).
    await db.execute(
        update(Conversation)
        .where(Conversation.user_id == current_user.id, Conversation.folder_id == folder_id)
        .values(folder_id=None)
    )
    await db.delete(folder)
    return None
