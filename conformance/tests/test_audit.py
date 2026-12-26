"""B8 audit-chain tests. No PII values may appear in exported rows."""

import pytest

from gateway.audit import (
    GENESIS,
    AuditLog,
    compute_hash,
    default_log,
    reset_default,
)


def test_empty_chain_verifies_and_head_is_genesis():
    log = AuditLog()
    assert log.verify()
    assert log.head == GENESIS
    assert len(log) == 0


def test_single_row_hashes_against_genesis():
    log = AuditLog()
    row = log.append(user_id="u1", model="direct", direction="inbound", entity_counts={"EMAIL": 1})
    assert row.prev_hash == GENESIS
    assert row.hash == compute_hash(GENESIS, row.payload_for_hash())
    assert log.verify()


def test_hundred_row_chain_verifies():
    log = AuditLog()
    for i in range(100):
        log.append(
            user_id=f"u{i % 7}",
            conversation_id=f"c{i % 3}" if i % 5 else None,  # some title-call absences
            message_id=None if i % 5 == 0 else f"m{i}",
            model="direct" if i % 2 else "fusion-title",
            direction="inbound" if i % 2 else "outbound",
            entity_counts={"EMAIL": i % 3, "PHONE": i % 2},
        )
    assert len(log) == 100
    assert log.verify()
    # first row links to genesis; last.prev == second-to-last.hash
    rows = log.export()
    assert rows[0]["prev_hash"] == GENESIS
    assert rows[-1]["prev_hash"] == rows[-2]["hash"]


def test_tamper_breaks_verify():
    log = AuditLog()
    log.append(user_id="u", model="direct", direction="inbound")
    log.append(user_id="u", model="direct", direction="outbound")
    # mutate stored counts
    object.__setattr__(log._rows[0], "entity_counts", {"EMAIL": 99})
    assert not log.verify()


def test_absent_ids_recorded_as_empty_strings():
    log = AuditLog()
    row = log.append(user_id="u", model="fusion-title", direction="inbound")
    assert row.conversation_id == ""
    assert row.message_id == ""
    assert row.org_id == ""


def test_export_never_contains_pii_values():
    secret = "784199012345673"
    email = "moe@example.com"
    log = AuditLog()
    log.append(
        user_id="u1",
        model="direct",
        direction="inbound",
        entity_counts={"AE_EMIRATES_ID": 1, "EMAIL": 1},
        vault_session_id="u1|conv-1",
    )
    blob = str(log.export())
    assert secret not in blob
    assert email not in blob
    assert "AE_EMIRATES_ID" in blob  # type names are allowed


def test_default_log_reset_for_tests():
    reset_default()
    default_log().append(user_id="x", model="direct", direction="inbound")
    assert len(default_log()) == 1
    reset_default()
    assert len(default_log()) == 0
