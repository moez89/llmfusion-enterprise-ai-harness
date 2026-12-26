"""Test P1-10: org_id partitioning in vault session keys.

Verifies that vault entries are partitioned by org to prevent cross-tenant leaks.
"""
import pytest
from gateway.pipeline import session_key_for


def test_session_key_includes_org_id():
    """Session key must include org_id as the first component."""
    key = session_key_for("org-acme", "user-123", "conv-abc")
    assert key.startswith("org-acme|"), f"Expected org prefix, got {key}"
    assert "user-123" in key
    assert "conv-abc" in key


def test_session_key_different_orgs_are_separate():
    """Same user/conversation in different orgs must have different keys."""
    key1 = session_key_for("org-acme", "user-123", "conv-abc")
    key2 = session_key_for("org-beta", "user-123", "conv-abc")
    assert key1 != key2
    assert key1.split("|")[0] == "org-acme"
    assert key2.split("|")[0] == "org-beta"


def test_session_key_same_org_same_user_same_convo_is_stable():
    """Same org/user/convo must produce identical keys."""
    key1 = session_key_for("org-acme", "user-123", "conv-abc")
    key2 = session_key_for("org-acme", "user-123", "conv-abc")
    assert key1 == key2


def test_session_key_missing_org_falls_back_to_unknown():
    """Missing org_id should fall back to 'unknown' prefix (should not happen in prod)."""
    key = session_key_for(None, "user-123", "conv-abc")
    assert key.startswith("unknown|"), f"Expected 'unknown' prefix, got {key}"


def test_session_key_adhoc_conversation():
    """Ad-hoc conversations without conversation_id use _adhoc_ marker."""
    key = session_key_for("org-acme", "user-123", None)
    assert "_adhoc_" in key
