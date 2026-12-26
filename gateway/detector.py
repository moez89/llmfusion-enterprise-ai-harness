"""B4-lite detector: regex + checksum GCC PII detection for the gateway.

Structured-identifier layer. Free-form entities (names, addresses, orgs)
come from the GLiNER sidecar via ner.py; this module detects:
- UAE Emirates ID (784 prefix, Luhn-validated)
- Saudi NID / Iqama (leading 1|2, Luhn variant)
- Qatar QID, Kuwait Civil ID, Bahrain CPR, Oman ID (format/checksum per B5)
- IBANs from every IBAN country (validated by python-stdnum's stdnum.iban)
- Emails, phones (+971/+966/+973/+974/+965/+968 formats)
- API keys / bearer-shaped secrets

Detection is candidate-generation only: a regex match becomes a *detection*
only if the corresponding B5 validator passes. Recall is intentionally
conservative — false negatives are the liability surface (PROJECT_CONTEXT §6),
so patterns are broad and validators do the precision work.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from stdnum import iban as _stdnum_iban

from .gcc_validators import _ARABIC_DIGITS, validate_ae_emirates_id, validate_bh_cpr, validate_indian_pan, validate_kw_civil_id, validate_om_civil_number, validate_passport, validate_qa_qid, validate_sa_national_id


@dataclass(frozen=True)
class Detection:
    entity_type: str
    value: str  # exact substring to replace


_DIGIT_RUN = r"[0-9٠-٩][0-9٠-٩\-\s]{6,25}[0-9٠-٩]"

# The leading lookbehind pins a match to the START of a local-part run: without
# it a long alphanumeric run (400k truncated tool result) retries every offset
# and the scan goes quadratic. Semantically identical — if the run start cannot
# match, no offset inside the same run can either.
EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+|00)(?:971|966|973|974|965|968)[\-\s]?\d{7,9}\b")
API_KEY_RE = re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b|\bBearer\s+[A-Za-z0-9\-_.]{24,}\b")
# Universal IBAN candidate: 2 letters + 2 check digits + 10-30 alphanumerics,
# optionally split by single spaces/hyphens. Greedy — over-long matches are
# trimmed group-by-group in `_iban_candidates` until stdnum validates them.
IBAN_RE = re.compile(
    r"\b[A-Za-z]{2}[0-9٠-٩]{2}(?:[ \-]?[A-Za-z0-9٠-٩]){10,30}"
)

# Candidate digit runs later validated per-country.
# Leading-digit classes carry their Arabic-Indic (U+0660-0669) and Extended
# Arabic-Indic (U+06F0-06F9) counterparts too: without them an all-Arabic-Indic
# id never matched at all, because only the TAIL classes accepted those digits
# (G7 leak benchmark, 2026-08-25 — SA/QA/KW/BH all leaked in Arabic script).
AE_ID_RE = re.compile(r"\b(?:784|٧٨٤|۷۸۴)[0-9٠-٩۰-۹\-]{12,18}\b")  # prefix in ASCII or Arabic-Indic
SA_ID_RE = re.compile(r"\b[12١٢۱۲][0-9٠-٩۰-۹\-]{9,16}\b")  # widened; validator filters to exactly 10
KW_ID_RE = re.compile(r"\b[123١٢٣۱۲۳][0-9٠-٩۰-۹]{11,17}\b")
QA_ID_RE = re.compile(r"\b[23٢٣۲۳][0-9٠-٩۰-۹]{10,16}\b")
BH_ID_RE = re.compile(r"\b[89٨٩۸۹][0-9٠-٩۰-۹]{8,14}\b")
OM_ID_RE = re.compile(r"\b\d{8,9}(?:[0-9٠-٩]{6,10})?\b")

# Country prefixes for generic digit-run fallback (used when context hints exist)
_COUNTRY_HINTS = {
    "emirates id": "AE_EMIRATES_ID", "هوية إماراتية": "AE_EMIRATES_ID",
    "national id": "SA_NATIONAL_ID", "iqama": "SA_NATIONAL_ID", "saudi": "SA_NATIONAL_ID",
    "اقامة": "SA_NATIONAL_ID", "إقامة": "SA_NATIONAL_ID",
    "civil id": "KW_CIVIL_ID", "qid": "QA_QID", "cpr": "BH_CPR",
    "pan": "IND_PAN", "pan card": "IND_PAN", "indian id": "IND_PAN",
    "passport": "PASSPORT",
}

# A context hint only applies within this many characters of the match span.
_HINT_WINDOW = 40


def _luhn_valid(digits: str) -> bool:
    total, parity = 0, 0
    for ch in reversed(digits):
        d = int(ch)
        if parity % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        parity += 1
    return total % 10 == 0


def normalize_iban(value: str) -> str:
    """Uppercase, map Arabic-Indic digits to ASCII, drop spaces/hyphens.
    Letters are KEPT — the country code is part of the mod-97 input."""
    return re.sub(r"[\s\-]", "", value.translate(_ARABIC_DIGITS)).upper()


def _valid_iban(raw: str) -> bool:
    candidate = normalize_iban(raw)
    return len(candidate) >= 15 and _stdnum_iban.is_valid(candidate)


def _iban_match(raw: str) -> str | None:
    """Trim trailing characters off a greedy candidate until it validates."""
    trimmed = raw
    while len(normalize_iban(trimmed)) >= 15:
        if _valid_iban(trimmed):
            return trimmed
        trimmed = trimmed[:-1].rstrip(" -")
    return None


def detect(text: str) -> list[Detection]:
    """Return unique detections, longest-value-first."""
    found: dict[str, Detection] = {}

    def add(entity_type: str, value: str):
        if value and value not in found:
            found[value] = Detection(entity_type=entity_type, value=value)

    for m in EMAIL_RE.finditer(text):
        add("EMAIL", m.group(0))
    for m in PHONE_RE.finditer(text):
        add("PHONE", m.group(0))
    for m in API_KEY_RE.finditer(text):
        add("API_KEY", m.group(0))
    for m in IBAN_RE.finditer(text):
        hit = _iban_match(m.group(0))
        if hit:
            add("IBAN", hit)

    # --- country IDs: candidates validated by B5 ---
    lowered = text.lower()

    def _hinted(default_type: str, start: int, end: int) -> str:
        """Pick the type of the CLOSEST hint within ±_HINT_WINDOW chars of the
        match span; fall back to the default when no hint is near."""
        best: tuple[int, str] | None = None
        for hint, etype in _COUNTRY_HINTS.items():
            pos = lowered.find(hint)
            while pos != -1:
                h_end = pos + len(hint)
                if h_end <= start:
                    dist = start - h_end
                elif pos >= end:
                    dist = pos - end
                else:
                    dist = 0
                if dist <= _HINT_WINDOW and (best is None or dist < best[0]):
                    best = (dist, etype)
                pos = lowered.find(hint, pos + 1)
        return best[1] if best else default_type

    for m in AE_ID_RE.finditer(text):
        if validate_ae_emirates_id(m.group(0)):
            add("AE_EMIRATES_ID", m.group(0))

    # Saudi: 10 digits exactly (validator enforces leading 1|2 + Luhn variant)
    for m in SA_ID_RE.finditer(text):
        raw = m.group(0)
        if len(raw) == 10 and validate_sa_national_id(raw):  # strict length first
            add(_hinted("SA_NATIONAL_ID", m.start(), m.end()), raw)
    # Indian PAN: 10 alphanumeric, 5 letters + 4 digits + 1 check letter
    for m in re.finditer(r"[A-Za-z]{5}[0-9]{4}[A-Za-z]", text):
        add("IND_PAN", m.group(0))
    # Kuwait: 12 digits exactly after validation
    for m in KW_ID_RE.finditer(text):
        raw = m.group(0)
        if len(raw) == 12 and validate_kw_civil_id(raw):
            add("KW_CIVIL_ID", raw)
    # Qatar: 11 digits
    for m in QA_ID_RE.finditer(text):
        raw = m.group(0)
        if len(raw) == 11 and validate_qa_qid(raw):
            add("QA_QID", raw)
    # Bahrain: 9 digits
    for m in BH_ID_RE.finditer(text):
        raw = m.group(0)
        if len(raw) == 9 and validate_bh_cpr(raw):
            add("BH_CPR", raw)
    # Passport: 2-letter country code + 6-9 digits
    for m in re.finditer(r"[A-Z]{2}[0-9]{6,9}", text):
        add("PASSPORT", m.group(0))
    # Oman: standalone 8-9 digits only when hinted (too generic otherwise)
    for m in OM_ID_RE.finditer(text):
        raw = m.group(0)
        if len(raw) in (8, 9) and validate_om_civil_number(raw):
            if any(h in lowered for h in ("oman", "عمان", "id number", "civil")):
                add("OM_CIVIL_NO", raw)

    # longest-first ordering happens at consumption site; keep insertion order here
    return list(found.values())
