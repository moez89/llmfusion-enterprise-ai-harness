"""Code-review data access layer."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..models.code_review import CodeReview


class CodeReviewRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_ingested(
        self,
        user_id: str,
        source: str,
        repo_ref: str,
        title: str,
        packed: dict,
    ) -> CodeReview:
        review = CodeReview(
            user_id=user_id,
            source=source,
            repo_ref=repo_ref,
            title=title,
            tree=packed["tree"],
            packed_code=packed["packed_code"],
            file_count=packed["file_count"],
            total_files=packed["total_files"],
            total_bytes=packed["total_bytes"],
            packed_chars=packed["packed_chars"],
            languages=packed["languages"],
            truncated=packed["truncated"],
            status="ingested",
        )
        self.db.add(review)
        await self.db.flush()
        await self.db.refresh(review)
        return review

    async def get_by_id(self, review_id: str, user_id: str) -> CodeReview | None:
        result = await self.db.execute(
            select(CodeReview).where(
                CodeReview.id == review_id,
                CodeReview.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: str) -> list[dict]:
        result = await self.db.execute(
            select(CodeReview)
            .where(CodeReview.user_id == user_id)
            .order_by(CodeReview.created_at.desc())
        )
        return [_serialize_summary(r) for r in result.scalars().all()]

    async def save_run(
        self,
        review: CodeReview,
        council_id: str | None,
        level: str,
        focus: str | None,
        stage1: list,
        stage2: list,
        stage3: dict,
        metadata: dict | None,
        cost_cents: int | None,
    ) -> CodeReview:
        review.council_id = council_id
        review.capability_level = level
        review.focus = focus
        review.stage1 = stage1
        review.stage2 = stage2
        review.stage3 = stage3
        review.metadata_ = metadata
        review.cost_cents = cost_cents
        review.status = "reviewed"
        review.error_message = None
        await self.db.flush()
        return review

    async def mark_running(self, review_id: str, user_id: str) -> CodeReview | None:
        """Flip the row to `running` and clear any prior error so the UI
        immediately sees the in-flight state in the history list."""
        review = await self.get_by_id(review_id, user_id)
        if review is None:
            return None
        review.status = "running"
        review.error_message = None
        await self.db.flush()
        return review

    async def mark_failed(self, review_id: str, user_id: str, message: str) -> CodeReview | None:
        """Record a failed run so it surfaces in the history list with a reason
        instead of silently disappearing."""
        review = await self.get_by_id(review_id, user_id)
        if review is None:
            return None
        review.status = "failed"
        review.error_message = (message or "Unknown error")[:2000]
        await self.db.flush()
        return review


def _serialize_summary(r: CodeReview) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "source": r.source,
        "repo_ref": r.repo_ref,
        "status": r.status,
        "error_message": r.error_message,
        "file_count": r.file_count,
        "languages": r.languages or [],
        "capability_level": r.capability_level,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def serialize_full(r: CodeReview) -> dict:
    """Full payload for the detail view (no packed_code — it's large and internal)."""
    return {
        "id": r.id,
        "title": r.title,
        "source": r.source,
        "repo_ref": r.repo_ref,
        "status": r.status,
        "error_message": r.error_message,
        "council_id": r.council_id,
        "tree": r.tree,
        "file_count": r.file_count,
        "total_files": r.total_files,
        "total_bytes": r.total_bytes,
        "languages": r.languages or [],
        "truncated": r.truncated,
        "capability_level": r.capability_level,
        "focus": r.focus,
        "stage1": r.stage1,
        "stage2": r.stage2,
        "stage3": r.stage3,
        "metadata": r.metadata_,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def serialize_ingest(r: CodeReview) -> dict:
    """Compact payload returned right after ingest — enough to render the summary card."""
    return {
        "id": r.id,
        "title": r.title,
        "source": r.source,
        "repo_ref": r.repo_ref,
        "status": r.status,
        "tree": r.tree,
        "file_count": r.file_count,
        "total_files": r.total_files,
        "total_bytes": r.total_bytes,
        "languages": r.languages or [],
        "truncated": r.truncated,
    }
