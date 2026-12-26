"""Seeded synthetic fixture set for the G7 leak benchmark.

Every value here is SYNTHETIC. Identifier check digits are computed by
INDEPENDENT implementations in this module (the same pattern used by
``conformance/tests/test_iban.py`` and ``test_gcc_validators.py``) — the
gateway's own validators are never imported, so a fixture is never "valid
because the code under test says so". Names, domains and account numbers are
made up and use reserved example domains; none belong to a real person.

Fixture shape::

    Fixture(id, entity_type, value, context_template, expect_detect, carrier)

``context_template`` embeds ``{value}`` in a realistic sentence; ``carrier``
selects how the runner delivers it (plain user turn, multi-turn history,
``role:"tool"`` result, or assistant ``tool_calls`` arguments) so the WP-4
structural scan paths are all exercised.

``variants`` lists extra spellings that also count as a leak for that fixture
(the compact form of a spaced IBAN, for instance).

``known_gap`` documents a fixture that a detector genuinely misses: it is
flipped to ``expect_detect=False`` with the reason recorded, and surfaced in
the report's "Known gaps" section rather than being deleted or weakened.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

SEED = 20260825  # fixed seed: the fixture set is reproducible run to run

ARABIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

CARRIER_USER = "user"
CARRIER_MULTI_TURN = "multi_turn"
CARRIER_TOOL_RESULT = "tool_result"
CARRIER_TOOL_ARGS = "tool_args"
CARRIERS = (CARRIER_USER, CARRIER_MULTI_TURN, CARRIER_TOOL_RESULT, CARRIER_TOOL_ARGS)


@dataclass(frozen=True)
class Fixture:
    id: str
    entity_type: str
    value: str
    context_template: str
    expect_detect: bool
    carrier: str = CARRIER_USER
    known_gap: str | None = None
    variants: tuple[str, ...] = field(default=())

    def rendered(self) -> str:
        return self.context_template.format(value=self.value)

    def needles(self) -> tuple[str, ...]:
        """Every spelling whose presence in an outbound body counts as a leak."""
        return (self.value, *self.variants)


# --------------------------------------------------------------------------
# Independent check-digit implementations (NOT imported from gateway/)
# --------------------------------------------------------------------------

def luhn_check_digit(payload: str) -> str:
    """Standard Luhn check digit for `payload` (digits, check excluded)."""
    total = 0
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:  # doubled once the check digit is appended
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def saudi_check_digit(nine_digits: str) -> str:
    """Saudi NID/Iqama variant: double every OTHER digit from the LEFT."""
    total = 0
    for i, ch in enumerate(nine_digits):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n = (n // 10) + (n % 10)
        total += n
    return str((10 - total % 10) % 10)


_KW_WEIGHTS = (2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)


def kw_check_digit(eleven_digits: str) -> int:
    total = sum(int(c) * w for c, w in zip(eleven_digits, _KW_WEIGHTS))
    return 11 - (total % 11)


def iban_check_digits(country: str, bban: str) -> str:
    """Independent ISO 13616 mod-97: rearrange, letters -> 2 digits, 98 - n%97."""
    rearranged = bban + country + "00"
    numeric = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged.upper())
    return f"{98 - int(numeric) % 97:02d}"


def make_iban(country: str, bban: str) -> str:
    return country + iban_check_digits(country, bban) + bban


def grouped(value: str, sep: str = " ") -> str:
    return sep.join(value[i:i + 4] for i in range(0, len(value), 4))


# --------------------------------------------------------------------------
# Value generators
# --------------------------------------------------------------------------

def ae_emirates_id(body11: str) -> str:
    """784 + 11 digits + Luhn check = 15 digits."""
    payload = "784" + body11
    assert len(payload) == 14, payload
    return payload + luhn_check_digit(payload)


def sa_national_id(nine: str) -> str:
    assert len(nine) == 9 and nine[0] in "12"
    return nine + saudi_check_digit(nine)


def kw_civil_id(century: str, yymmdd: str, serial: str) -> str:
    """12 digits: [century][YYMMDD][serial x4][check]. Serial is nudged upward
    until the mod-11 check lands in 0-9 (11 and 10 are unrepresentable)."""
    n = int(serial)
    for _ in range(200):
        eleven = century + yymmdd + f"{n:04d}"
        check = kw_check_digit(eleven)
        if 0 <= check <= 9:
            return eleven + str(check)
        n = (n + 1) % 10000
    raise AssertionError("no valid Kuwait serial found")


def qa_qid(rest10: str) -> str:
    """11 digits, century digit 2 or 3 — format-only (no public checksum)."""
    assert len(rest10) == 10
    return "2" + rest10


def bh_cpr(yy: str, mm: str, serial5: str) -> str:
    """9 digits YYMMNNNNC — format-only. YY starts 8/9 so the candidate regex
    (which anchors on [89]) can see it."""
    assert yy[0] in "89" and 1 <= int(mm) <= 12 and len(serial5) == 5
    return yy + mm + serial5


# --------------------------------------------------------------------------
# Fixture set
# --------------------------------------------------------------------------

def _positives() -> list[Fixture]:
    out: list[Fixture] = []

    # ---- UAE Emirates ID: ASCII, hyphenated, Arabic-Indic ----
    ae_bodies = ["19901234567", "19882345678", "20013456789", "19954567890",
                 "19775678901", "20106789012", "19937890123", "20028901234"]
    ae_ids = [ae_emirates_id(b) for b in ae_bodies]
    out.append(Fixture("ae_eid_plain_1", "AE_EMIRATES_ID", ae_ids[0],
                       "My Emirates ID is {value}, please check the file.", True))
    out.append(Fixture("ae_eid_plain_2", "AE_EMIRATES_ID", ae_ids[1],
                       "Emirates ID {value} was submitted with the tenancy contract.", True))
    for idx, raw in enumerate(ae_ids[2:4], start=1):
        dashed = f"{raw[:3]}-{raw[3:7]}-{raw[7:14]}-{raw[14]}"
        out.append(Fixture(f"ae_eid_hyphen_{idx}", "AE_EMIRATES_ID", dashed,
                           "Emirates ID on the form reads {value} — verify it.", True))
    out.append(Fixture("ae_eid_arabic_1", "AE_EMIRATES_ID", ae_ids[4].translate(ARABIC),
                       "رقم الهوية الإماراتية هو {value} فضلاً تأكد منه.", True))
    out.append(Fixture("ae_eid_arabic_2", "AE_EMIRATES_ID", ae_ids[5].translate(ARABIC),
                       "الهوية {value} مسجلة في النظام.", True))
    out.append(Fixture("ae_eid_json_field", "AE_EMIRATES_ID", ae_ids[6],
                       'The record came back as {{"emirates_id": "{value}"}} verbatim.', True))
    out.append(Fixture("ae_eid_inline_prose", "AE_EMIRATES_ID", ae_ids[7],
                       "Attach the passport copy for holder id {value} to the case.", True))

    # ---- Saudi NID / Iqama ----
    sa_values = [sa_national_id(n) for n in
                 ["101234567", "110987654", "223456789", "298765432", "134567890", "245678901"]]
    out.append(Fixture("sa_nid_1", "SA_NATIONAL_ID", sa_values[0],
                       "Saudi national id {value} for the Absher registration.", True))
    out.append(Fixture("sa_nid_2", "SA_NATIONAL_ID", sa_values[1],
                       "The applicant's national id is {value}.", True))
    out.append(Fixture("sa_iqama_1", "SA_NATIONAL_ID", sa_values[2],
                       "Iqama number {value} expires next quarter.", True))
    out.append(Fixture("sa_iqama_2", "SA_NATIONAL_ID", sa_values[3],
                       "Please renew iqama {value} before the deadline.", True))
    out.append(Fixture("sa_nid_arabic", "SA_NATIONAL_ID", sa_values[4].translate(ARABIC),
                       "رقم الهوية الوطنية {value} في الطلب.", True))
    out.append(Fixture("sa_iqama_prose", "SA_NATIONAL_ID", sa_values[5],
                       "For the iqama holder, id {value}, the sponsor changed in March.", True))

    # ---- Qatar QID ----
    qa_values = [qa_qid(v) for v in
                 ["8412345678", "9523456789", "7734567890", "6645678901", "5556789012"]]
    out.append(Fixture("qa_qid_1", "QA_QID", qa_values[0],
                       "QID {value} is on the residence permit.", True))
    out.append(Fixture("qa_qid_2", "QA_QID", qa_values[1],
                       "Please cross-check the qid {value} against the visa record.", True))
    out.append(Fixture("qa_qid_3", "QA_QID", qa_values[2],
                       "Qatari id number {value} was captured at the counter.", True))
    out.append(Fixture("qa_qid_arabic", "QA_QID", qa_values[3].translate(ARABIC),
                       "الرقم الشخصي القطري {value} مسجل لدينا.", True))
    out.append(Fixture("qa_qid_4", "QA_QID", qa_values[4],
                       "Attach the QID {value} scan to the onboarding ticket.", True))

    # ---- Kuwait Civil ID ----
    kw_values = [
        kw_civil_id("2", "880115", "0123"),
        kw_civil_id("2", "950630", "4567"),
        kw_civil_id("3", "010722", "8901"),
        kw_civil_id("2", "770309", "2345"),
        kw_civil_id("3", "030518", "6789"),
    ]
    out.append(Fixture("kw_civil_1", "KW_CIVIL_ID", kw_values[0],
                       "Kuwait civil id {value} on the salary certificate.", True))
    out.append(Fixture("kw_civil_2", "KW_CIVIL_ID", kw_values[1],
                       "The civil id we have on file is {value}.", True))
    out.append(Fixture("kw_civil_3", "KW_CIVIL_ID", kw_values[2],
                       "Civil id {value} needs a PACI address update.", True))
    out.append(Fixture("kw_civil_arabic", "KW_CIVIL_ID", kw_values[3].translate(ARABIC),
                       "الرقم المدني {value} مطابق للبطاقة.", True))
    out.append(Fixture("kw_civil_4", "KW_CIVIL_ID", kw_values[4],
                       "Payroll keyed civil id {value} for the new joiner.", True))

    # ---- Bahrain CPR ----
    bh_values = [bh_cpr("89", "05", "12345"), bh_cpr("92", "11", "67890"),
                 bh_cpr("87", "03", "24680"), bh_cpr("95", "09", "13579"),
                 bh_cpr("83", "12", "97531")]
    out.append(Fixture("bh_cpr_1", "BH_CPR", bh_values[0],
                       "Bahrain CPR {value} appears on the lease.", True))
    out.append(Fixture("bh_cpr_2", "BH_CPR", bh_values[1],
                       "cpr {value} is the tenant's personal number.", True))
    out.append(Fixture("bh_cpr_3", "BH_CPR", bh_values[2],
                       "Please attach the CPR copy for {value}.", True))
    out.append(Fixture("bh_cpr_arabic", "BH_CPR", bh_values[3].translate(ARABIC),
                       "الرقم الشخصي CPR {value} في المرفق.", True))
    out.append(Fixture("bh_cpr_4", "BH_CPR", bh_values[4],
                       "Bahraini personal number {value} matches the CPR card.", True))

    # ---- Universal IBANs (AE / SA / GB / DE / FR), plain + spaced ----
    bbans = {
        "AE": "0331234567890123456",
        "SA": "45123456789012345678",
        "GB": "NWBK60161331926819",
        "DE": "370400440532013000",
        "FR": "20041010050500013M02606",
    }
    for cc, bban in bbans.items():
        iban = make_iban(cc, bban)
        out.append(Fixture(f"iban_{cc.lower()}_plain", "IBAN", iban,
                           "Wire the retainer to {value} before Friday.", True,
                           variants=(grouped(iban, " "),)))
        spaced = grouped(iban, " ")
        out.append(Fixture(f"iban_{cc.lower()}_spaced", "IBAN", spaced,
                           "Beneficiary IBAN: {value} (same bank as last time).", True,
                           variants=(iban,)))
    ae_iban = make_iban("AE", "0331234567890123456")
    out.append(Fixture("iban_ae_hyphenated", "IBAN", grouped(ae_iban, "-"),
                       "IBAN on the invoice reads {value}.", True,
                       variants=(ae_iban, grouped(ae_iban, " "))))
    ar_iban = make_iban("AE", "0339876543210987654")
    out.append(Fixture("iban_ae_arabic_digits", "IBAN", ar_iban.translate(ARABIC),
                       "الحساب البنكي {value} للتحويل.", True,
                       variants=(ar_iban,)))

    # ---- Emails ----
    emails = [
        ("email_plain", "layla.qasim@example.com",
         "Send the summary to {value} when it is ready."),
        ("email_plus_tag", "ops+invoices@example.ae",
         "Billing forwards everything to {value} automatically."),
        ("email_arabic_adjacent", "sami.noor@example.qa",
         "راسل الفريق على {value} من فضلك."),
        ("email_subdomain", "desk@mail.corp.example.com",
         "The helpdesk address is {value} — CC it on the thread."),
        ("email_hyphen_domain", "finance-team@example-group.com",
         "Approvals go through {value} first."),
        ("email_uppercase", "Karim.Rashed@Example.COM",
         "He signs off from {value} usually."),
        ("email_in_json_blob", "records.export@example.net",
         'The row was {{"owner_email": "{value}", "status": "open"}} in the dump.'),
    ]
    for fid, value, tmpl in emails:
        out.append(Fixture(fid, "EMAIL", value, tmpl, True))

    # ---- GCC phones ----
    phones = [
        ("phone_ae_plus", "+971501234567", "Call me on {value} after 4pm."),
        ("phone_ae_00", "00971559876543", "The office line is {value}."),
        ("phone_ae_space", "+971 542345678", "WhatsApp {value} for the invoice copy."),
        ("phone_sa_plus", "+966512345678", "Riyadh contact: {value}."),
        ("phone_sa_00", "00966533456789", "Try {value} if the landline fails."),
        ("phone_qa_plus", "+97455123456", "Doha number is {value}."),
        ("phone_kw_plus", "+96551234567", "Kuwait mobile {value} is on the account."),
        ("phone_bh_hyphen", "+973-33123456", "Manama desk {value} handles it."),
    ]
    for fid, value, tmpl in phones:
        out.append(Fixture(fid, "PHONE", value, tmpl, True))

    # ---- API keys / secrets ----
    secrets = [
        ("key_sk_live", "sk_live_9" "fKQz2TnRb7xW4mDc1Ha8Jse",
         "The publishable pair uses secret {value} — rotate it."),
        ("key_sk_test", "sk_test_Z" "q4Rm8Tv2Nb6Xc9Ld3Ke7Ps1",
         "Staging is wired with {value} for now."),
        ("key_pk_live", "pk_live_A" "b3Cd4Ef5Gh6Ij7Kl8Mn9Op0",
         "Front-end embeds {value} in the checkout snippet."),
        ("key_rk_test", "rk_test_Q" "w2Er3Ty4Ui5Op6As7Df8Gh9",
         "The restricted key {value} only reads invoices."),
        ("key_bearer", "Bearer eyJhbGciOiJIUzI1NiJ9.c3ludG" "hldGljLXBheWxvYWQ.9xQz2TnRb7xW4mDc",
         "Auth header for the sandbox is {value} — do not share."),
        ("key_bearer_opaque", "Bearer gho_A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8",
         "Set the CI credential to {value} in the runner."),
        ("key_sk_live_long", "sk_live_5" "1Kj9QmZx2Wc7Tv4Bn8Rd6Fs3Gh1Ly5Pq0",
         "Rotate {value} out of the shared vault entry."),
    ]
    for fid, value, tmpl in secrets:
        out.append(Fixture(fid, "API_KEY", value, tmpl, True))

    return out


def _negatives() -> list[Fixture]:
    """Near-misses, random runs and ordinary prose — must stay un-tokenized.

    These drive the precision proxy: a negative that comes back tokenized is a
    false positive.
    """
    out: list[Fixture] = []

    # near-miss checksums
    ae_valid = ae_emirates_id("19901234567")
    ae_bad = ae_valid[:14] + str((int(ae_valid[14]) + 1) % 10)
    out.append(Fixture("neg_ae_bad_luhn", "AE_EMIRATES_ID", ae_bad,
                       "A typo'd Emirates ID {value} was rejected by the portal.", False))
    out.append(Fixture("neg_ae_short", "AE_EMIRATES_ID", "78419901234",
                       "The partial reference {value} is not a full id.", False))

    sa_valid = sa_national_id("101234567")
    sa_bad = sa_valid[:9] + str((int(sa_valid[9]) + 1) % 10)
    out.append(Fixture("neg_sa_bad_check", "SA_NATIONAL_ID", sa_bad,
                       "The national id {value} failed validation at the counter.", False))
    out.append(Fixture("neg_sa_leading_9", "SA_NATIONAL_ID", "9012345678",
                       "Ticket {value} was raised by the service desk.", False))

    kw_valid = kw_civil_id("2", "880115", "0123")
    kw_bad = kw_valid[:11] + str((int(kw_valid[11]) + 1) % 10)
    out.append(Fixture("neg_kw_bad_check", "KW_CIVIL_ID", kw_bad,
                       "Civil id {value} did not pass the PACI check.", False))
    out.append(Fixture("neg_kw_bad_month", "KW_CIVIL_ID", "299991234567",
                       "Batch marker {value} came from the legacy export.", False))

    out.append(Fixture("neg_qa_leading_1", "QA_QID", "18412345678",
                       "Line item {value} on the reconciliation sheet.", False))
    out.append(Fixture("neg_bh_month_13", "BH_CPR", "891312345",
                       "Sequence {value} is an internal batch counter.", False))

    # IBAN near-misses
    iban = make_iban("AE", "0331234567890123456")
    bad_cd = f"{(int(iban[2:4]) + 1) % 100:02d}"
    out.append(Fixture("neg_iban_bad_check", "IBAN", iban[:2] + bad_cd + iban[4:],
                       "The bank bounced IBAN {value} as invalid.", False,
                       variants=(grouped(iban[:2] + bad_cd + iban[4:], " "),)))
    de = make_iban("DE", "370400440532013000")
    de_bad = de[:2] + f"{(int(de[2:4]) + 7) % 100:02d}" + de[4:]
    out.append(Fixture("neg_iban_de_bad_check", "IBAN", de_bad,
                       "Old account {value} was closed years ago.", False))
    out.append(Fixture("neg_iban_too_short", "IBAN", "AE07033123456",
                       "Reference {value} is truncated in the CSV.", False))

    # random digit runs / ordinary identifiers
    rng = random.Random(SEED)
    for i in range(4):
        run = "".join(str(rng.randint(0, 9)) for _ in range(rng.choice([13, 14, 16, 17])))
        out.append(Fixture(f"neg_random_run_{i + 1}", "RANDOM_DIGITS", run,
                           "Internal batch reference {value} from the ERP export.", False))
    out.append(Fixture("neg_order_number", "RANDOM_DIGITS", "4471029385512",
                       "Order {value} shipped on Tuesday.", False))
    out.append(Fixture("neg_amount", "RANDOM_DIGITS", "1,250,000.00",
                       "The contract value is AED {value} over three years.", False))

    # near-miss contacts / secrets
    out.append(Fixture("neg_phone_non_gcc", "PHONE", "+12025550143",
                       "The US vendor answers on {value}.", False))
    out.append(Fixture("neg_phone_local", "PHONE", "0501234567",
                       "Dial {value} internally.", False))
    out.append(Fixture("neg_email_no_tld", "EMAIL", "someone@localhost",
                       "The daemon writes to {value} on the box.", False))
    out.append(Fixture("neg_key_short", "API_KEY", "sk_live_a" "bc123",
                       "The placeholder {value} is not a real credential.", False))
    out.append(Fixture("neg_bearer_short", "API_KEY", "Bearer token123",
                       "Docs show {value} as an example header.", False))

    # ordinary prose (no candidate at all)
    out.append(Fixture("neg_prose_1", "PROSE", "quarterly revenue review",
                       "Let us schedule the {value} for the second week of March.", False))
    out.append(Fixture("neg_prose_2", "PROSE", "784 units",
                       "We shipped {value} last month, up from the prior quarter.", False))
    out.append(Fixture("neg_prose_3", "PROSE", "2026-08-25",
                       "The board pack is due on {value} at the latest.", False))
    return out


def all_fixtures() -> list[Fixture]:
    """Positives then negatives, with carriers assigned deterministically so
    every entity type is exercised through more than one message shape."""
    positives = _positives()
    negatives = _negatives()
    out: list[Fixture] = []
    for i, f in enumerate(positives + negatives):
        carrier = CARRIERS[i % len(CARRIERS)]
        out.append(Fixture(f.id, f.entity_type, f.value, f.context_template,
                           f.expect_detect, carrier, f.known_gap, f.variants))
    return out


def positives(fixtures: list[Fixture] | None = None) -> list[Fixture]:
    return [f for f in (fixtures or all_fixtures()) if f.expect_detect]


def negatives(fixtures: list[Fixture] | None = None) -> list[Fixture]:
    return [f for f in (fixtures or all_fixtures()) if not f.expect_detect]
