"""B4-lite detector tests. All PII values are synthetic; check digits computed
in-test so fixtures are valid by construction."""

import pytest

from gateway import vault as vmod
from gateway.detector import detect
from gateway.vault import Tokenizer, VaultSession


@pytest.fixture(autouse=True)
def fresh_secret():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    yield
    vmod.set_secret(old)


def luhn_check_digit(payload: str) -> str:
    total = 0
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def saudi_check_digit(nine: str) -> str:
    total = 0
    for i, ch in enumerate(nine):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n = n // 10 + n % 10
        total += n
    return str((10 - total % 10) % 10)


def test_detects_valid_emirates_id():
    payload = "78419901234567"
    eid = payload + luhn_check_digit(payload)
    dets = detect(f"My Emirates ID is {eid} please verify")
    types = {d.entity_type for d in dets}
    values = {d.value for d in dets}
    assert "AE_EMIRATES_ID" in types
    assert eid in values


def test_rejects_invalid_emirates_id_checksum():
    payload = "78419901234567"
    bad = payload + luhn_check_digit(payload)
    bad = bad[:-1] + str((int(bad[-1]) + 1) % 10)  # corrupt check digit
    dets = detect(f"ID {bad} here")
    assert not any(d.entity_type == "AE_EMIRATES_ID" for d in dets)


def test_detects_valid_saudi_id():
    nine = "101234567"
    sid = nine + saudi_check_digit(nine)  # exactly 10 digits, validator-legal
    dets = detect(f"Iqama {sid}")
    assert any(d.entity_type.startswith("SA_") for d in dets), f"got {dets}"


def test_detects_email_phone_api_key():
    text = (
        "Contact moe@example.com or +971501234567. "
        "Key: sk_live_abcdefghijklmnop1234"
    )
    dets = detect(text)
    types = {d.entity_type for d in dets}
    assert "EMAIL" in types
    assert "PHONE" in types
    assert "API_KEY" in types


def test_no_false_positive_on_random_digits():
    text = "Order 12345 shipped, invoice 987654321, ref ABC-123."
    dets = detect(text)
    id_detections = [d for d in dets if d.entity_type.endswith("_ID") or d.entity_type.endswith("CPR")]
    assert id_detections == []


def test_detection_values_are_exact_substrings():
    text = "email moe@example.com now"
    for d in detect(text):
        assert d.value in text


def test_end_to_end_anonymize_deanonymize():
    """Full pipeline: text -> detections -> tokens -> back to plaintext."""
    payload = "78419901234567"
    eid = payload + luhn_check_digit(payload)
    original = f"Customer {eid} email moe@example.com needs follow-up."
    clock_t = 1000.0

    class FixedClock:
        def __call__(self):
            return clock_t

    sess = VaultSession(now=FixedClock())
    tz = Tokenizer(sess)

    detections = [(d.entity_type, d.value) for d in detect(original)]
    tokenized = tz.anonymize_text(original, detections)
    assert eid not in tokenized
    assert "moe@example.com" not in tokenized
    assert "<AEI_" in tokenized and "<E_" in tokenized
    assert "@example.com" not in tokenized

    restored, unresolved = tz.deanonymize_text(tokenized)
    assert restored == original
    assert unresolved == []


def _sa_id(nine: str = "101234567") -> str:
    return nine + saudi_check_digit(nine)


def test_qid_hint_does_not_steal_the_saudi_id_label():
    """F12: 'QID' next to an 11-digit value must not relabel a nearby 10-digit
    Saudi ID — proximity, not mere presence, decides the hint."""
    sid = _sa_id()
    dets = {d.value: d.entity_type for d in detect(f"QID 29012345678 and Saudi ID {sid}")}
    assert dets[sid] == "SA_NATIONAL_ID"
    assert dets["29012345678"] == "QA_QID"


def test_adjacent_iqama_keeps_sa_label():
    sid = _sa_id("102345678")
    dets = {d.value: d.entity_type for d in detect(f"iqama {sid} expires soon")}
    assert dets[sid].startswith("SA_")


def test_far_away_qid_hint_is_ignored():
    sid = _sa_id("103456789")
    filler = "The onboarding pack was returned unsigned, " * 4  # >100 chars
    dets = {d.value: d.entity_type for d in detect(f"QID reference desk. {filler}ID {sid}")}
    assert dets[sid] == "SA_NATIONAL_ID"


def test_arabic_indic_emirates_id_detected():
    payload = "78419951234567"
    eid = payload + luhn_check_digit(payload)
    arabic = eid.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    dets = detect(f"هوية إماراتية {arabic}")
    assert any(d.entity_type == "AE_EMIRATES_ID" for d in dets)
