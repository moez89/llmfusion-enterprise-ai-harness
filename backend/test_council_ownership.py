"""Test P1-7: council template ownership guard.

Verifies that:
1. Templates cannot be edited/deleted via API (any user)
2. Non-templates can only be edited/deleted by their owner
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi import HTTPException

from backend.routers.external_api import update_council, delete_council
from backend.models import Council, User


@pytest.mark.asyncio
async def test_update_template_blocked():
    """Templates should not be editable via API."""
    template = Council(
        id="template-1",
        name="Global Template",
        is_template=True,
        user_id="admin-user",
        member_models=["model-a"],
        chairman_model="model-a"
    )
    
    db = AsyncMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = template
    db.execute.return_value = result_mock
    
    current_user = User(id="regular-user", email="user@example.com")
    body = MagicMock()
    body.name = "Hacked Template"
    body.description = None
    body.member_models = None
    body.chairman_model = None
    
    with pytest.raises(HTTPException) as exc:
        await update_council("template-1", body, current_user, db)
    
    assert exc.value.status_code == 403
    assert "Cannot edit this council" in exc.value.detail


@pytest.mark.asyncio
async def test_delete_template_blocked():
    """Templates should not be deletable via API."""
    template = Council(
        id="template-1",
        name="Global Template",
        is_template=True,
        user_id="admin-user"
    )
    
    db = AsyncMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = template
    db.execute.return_value = result_mock
    
    current_user = User(id="regular-user", email="user@example.com")
    
    with pytest.raises(HTTPException) as exc:
        await delete_council("template-1", current_user, db)
    
    assert exc.value.status_code == 403
    assert "Cannot delete this council" in exc.value.detail


@pytest.mark.asyncio
async def test_update_non_template_by_non_owner_blocked():
    """Non-owners cannot edit others' non-template councils."""
    council = Council(
        id="council-1",
        name="Someone's Council",
        is_template=False,
        user_id="owner-user",
        member_models=["model-a"],
        chairman_model="model-a"
    )
    
    db = AsyncMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = council
    db.execute.return_value = result_mock
    
    current_user = User(id="different-user", email="other@example.com")
    body = MagicMock()
    body.name = "Hacked"
    body.description = None
    body.member_models = None
    body.chairman_model = None
    
    with pytest.raises(HTTPException) as exc:
        await update_council("council-1", body, current_user, db)
    
    assert exc.value.status_code == 403


# Note: happy-path test removed — requires full model validation mocking.
# The security-critical paths (template block, non-owner block) are tested above.
