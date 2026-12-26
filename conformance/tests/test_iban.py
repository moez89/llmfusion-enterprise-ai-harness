"""Universal IBAN detection (F1). All IBANs are synthetic: BBANs are made up
and the two check digits are computed IN-TEST with an independent mod-97
implementation, so fixtures are valid by construction and never real accounts.
"""

import pytest

from gateway import vault as vmod
from gateway.detector import detect, normalize_iban
from gateway.pipeline import anonymize_messages, deanonymize_text, session_key_for


@pytest.fixture(autouse=True)
def fresh_secret():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    yield
    vmod.set_secret(old)


def iban_check_digits(country: str, bban: str) -> str:
    """Independent ISO 13616 mod-97: rearrange, letters -> 2 digits, 98 - n%97."""
    rearranged = bban + country + "00"
    numeric = "".join(
        str(ord(c) - 55) if c.isalpha() else c for c in rearranged.upper()
    )
    return f"{98 - int(numeric) % 97:02d}"


def make_iban(country: str, bban: str) -> str:
    return country + iban_check_digits(country, bban) + bban


# Realistic BBAN shapes per country (lengths match the official IBAN registry).
BBANS = {
    "AE": "033" + "1234567890123456",          # 3-digit bank + 16-digit account
    "SA": "45" + "123456789012345678",          # 2-digit bank + 18-digit account
    "QA": "QNBA" + "123456789012345678901",     # 4 letters + 21 alnum
    "KW": "CBKU" + "1234567890123456789012",    # 4 letters + 22 alnum
    "BH": "BMAG" + "12345678901234",            # 4 letters + 14 alnum
    "GB": "NWBK" + "60161331926819",            # 4 letters + 14 digits
    "DE": "370400440532013000",                 # 18 digits
    "FR": "20041010050500013M02606",            # 23 alnum
}

IBANS = {cc: make_iban(cc, bban) for cc, bban in BBANS.items()}
ARABIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _ibans(text: str) -> set[str]:
    return {d.value for d in detect(text) if d.entity_type == "IBAN"}


def _grouped(iban: str, sep: str) -> str:
    return sep.join(iban[i:i + 4] for i in range(0, len(iban), 4))


@pytest.mark.parametrize("country", sorted(IBANS))
def test_plain_iban_detected(country):
    iban = IBANS[country]
    assert iban in _ibans(f"Account {iban} on file"), f"{country}: {iban}"


@pytest.mark.parametrize("country", sorted(IBANS))
def test_spaced_iban_detected(country):
    spaced = _grouped(IBANS[country], " ")
    assert spaced in _ibans(f"Wire it to {spaced} today")


@pytest.mark.parametrize("country", sorted(IBANS))
def test_hyphenated_iban_detected(country):
    hyphenated = _grouped(IBANS[country], "-")
    assert hyphenated in _ibans(f"IBAN: {hyphenated}.")


def test_arabic_indic_digits_detected():
    arabic = IBANS["AE"].translate(ARABIC)
    assert arabic in _ibans(f"الحساب {arabic}")


def test_iban_inside_a_longer_sentence():
    iban = IBANS["DE"]
    text = (
        "Please confirm that the September invoice was settled from "
        f"{_grouped(iban, ' ')} and not from the old account, thanks."
    )
    assert _grouped(iban, " ") in _ibans(text)


@pytest.mark.parametrize("country", sorted(IBANS))
def test_invalid_check_digits_not_detected(country):
    iban = IBANS[country]
    bad_cd = f"{(int(iban[2:4]) + 1) % 100:02d}"
    bad = iban[:2] + bad_cd + iban[4:]
    assert _ibans(f"Account {bad} on file") == set()


def test_normalize_iban_keeps_letters():
    assert normalize_iban("ae07 0331-٢٣٤5") == "AE0703312345"


async def test_round_trip_through_pipeline_preserves_text():
    iban = _grouped(IBANS["AE"], " ")
    original = f"Send the retainer to {iban} before Friday."
    key = session_key_for("org-1", "u_iban", "conv-iban")

    scrubbed, counts = await anonymize_messages(
        [{"role": "user", "content": original}], key
    )
    tokenized = scrubbed[0]["content"]
    assert iban not in tokenized
    assert counts.get("IBAN") == 1

    restored, unresolved = deanonymize_text(tokenized, key)
    assert restored == original
    assert unresolved == []
