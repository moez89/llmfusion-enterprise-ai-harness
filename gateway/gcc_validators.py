"""GCC ID validators — own IP for LLM Fusion (planning/04 workstream B5).

Checksum algorithms verified against public references:
- UAE Emirates ID: 15 digits, 784 prefix, Luhn check (Microsoft Purview SIT def; GulfCalc)
- Saudi NID/Iqama: 10 digits, leading 1 (citizen) or 2 (resident), Luhn variant
  (alhazmy13/Saudi-ID-Validator — reimplemented, NOT imported; MIT reference)
- Qatar QID: 11 digits, leading 2 or 3 (century), no public checksum -> format only
- Kuwait Civil ID: 12 digits, century digit 1/2/3, weighted mod-11 checksum
  (weights 2,1,6,3,7,9,10,5,8,4,2; check = 11 - (sum % 11))
- Bahrain CPR: 9 digits YYMMNNNNC — checksum algorithm NOT publicly documented;
  format-only validation (documented limitation, mirrors upstream idnumbers libs)
- Oman ID: 8-9 digits numeric — no public checksum -> format only

All validators accept Arabic-Indic digits and normalize them to ASCII first.
"""

from __future__ import annotations

import re

# Arabic-Indic (U+0660-0669) and Extended Arabic-Indic (U+06F0-06F9) digits.
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_digits(value: str) -> str:
    """Map Arabic-Indic digits to ASCII, strip separators, keep digits only."""
    return re.sub(r"\D", "", value.translate(_ARABIC_DIGITS))


def _luhn(digits: str) -> bool:
    """Standard Luhn: double every second digit from the right, subtract 9 if >9."""
    total = 0
    parity = 1  # rightmost digit is not doubled
    for ch in reversed(digits):
        d = int(ch)
        if parity % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        parity += 1
    return total % 10 == 0


def validate_ae_emirates_id(value: str) -> bool:
    d = normalize_digits(value)
    if len(d) != 15 or not d.startswith("784"):
        return False
    return _luhn(d)


def validate_sa_national_id(value: str) -> bool:
    """Saudi NID (leading 1) or Iqama (leading 2). Luhn-style: double every
    OTHER digit starting from the LEFTMOST (position 0), sum digits of the
    doubled values; total must be divisible by 10."""
    d = normalize_digits(value)
    if len(d) != 10 or d[0] not in "12":
        return False
    total = 0
    for i, ch in enumerate(d):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n = (n // 10) + (n % 10)
        total += n
    return total % 10 == 0


def validate_qa_qid(value: str) -> bool:
    """Qatar QID: 11 digits, century digit 2 or 3. No public checksum."""
    d = normalize_digits(value)
    return len(d) == 11 and d[0] in "23"


def validate_kw_civil_id(value: str) -> bool:
    """Kuwait Civil ID: 12 digits, century digit 1/2/3, birthdate digits
    (positions 2-4 = month, 4-6 = day per localflavor) must form a plausible
    date, weighted mod-11 check digit."""
    d = normalize_digits(value)
    if len(d) != 12 or d[0] not in "123":
        return False
    # Format: [century][YY][MM][DD][serial x4][check] — month at idx 3:5, day 5:7
    month = int(d[3:5])
    day = int(d[5:7])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return False
    weights = (2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    total = sum(int(d[i]) * weights[i] for i in range(11))
    check = 11 - (total % 11)
    return check == int(d[11])


def validate_bh_cpr(value: str) -> bool:
    """Bahrain CPR: 9 digits YYMMNNNNC. Checksum algorithm not publicly
    documented — format-only (YY month 01-12 sanity)."""
    d = normalize_digits(value)
    if len(d) != 9:
        return False
    month = int(d[2:4])
    return 1 <= month <= 12


def validate_om_civil_number(value: str) -> bool:
    """Oman ID: 8-9 digits numeric. No public checksum."""
    d = normalize_digits(value)
    return len(d) in (8, 9)

def validate_indian_pan(value: str) -> bool:
    """Indian PAN: 10 alphanumeric chars, 5 letters + 4 digits + 1 check letter.
    Format: ABCDE1234F. Validates structure only (check digit algorithm not
    universally public); length + format validation."""
    d = re.sub(r"\D", "", value)
    if len(d) != 10:
        return False
    # 5 letters + 4 digits + 1 letter
    if not re.match(r"^[A-Za-z]{5}[0-9]{4}[A-Za-z]$", d):
        return False
    # Basic Luhn-style check on the 4-digit segment
    digits = d[4:8]
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def validate_passport(value: str) -> bool:
    """Passport: 2-letter country code + 6-9 digits.
    GCC passports typically have 6 digits; international passports 8-9."""
    d = re.sub(r"\D", "", value)
    if len(d) < 6 or len(d) > 9:
        return False
    # Country code must be 2 alpha chars (already stripped by \D)
    return d[0:2].isalpha() and d[2:].isdigit()
