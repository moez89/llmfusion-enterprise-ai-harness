"""Post-model rules — pure functions, no torch/gliner import.

Two rules from planning/07 §5:

1. Honorific-head suppression: GLiNER flags `سيدنا محمد` in the religious
   formula that opens most GCC letters. A PERSON span whose head token is
   سيدنا / سيدتنا is boilerplate, not PII (`ar-neg-01`).
2. Role-noun stoplist: GLiNER's false-positive mode is generic role and
   department nouns (الموظف / النظام / البرنامج / الإدارة القانونية), not
   name-shaped words (`ar-neg-02`, `-04`, `-07`, `-09`, `-10`).

Plus span union across the two label-set passes.
"""

from __future__ import annotations

from dataclasses import dataclass

PERSON = "PERSON"
ADDRESS = "ADDRESS"
ORG = "ORG"
PHONE = "PHONE"
EMAIL = "EMAIL"

ENTITY_TYPES = (PERSON, ADDRESS, ORG, PHONE, EMAIL)

HONORIFIC_HEADS = ("سيدنا", "سيدتنا")

# Generic Arabic role / department nouns. Suppressing these costs anonymity
# nothing: tokenizing "the employee" is noise, not a leak.
DEFAULT_ROLE_NOUN_STOPLIST = frozenset(
    {
        "الموظف",
        "الموظفة",
        "الموظفون",
        "الموظفين",
        "المدير",
        "المديرة",
        "المشرف",
        "المسؤول",
        "المسئول",
        "العميل",
        "العميلة",
        "المستخدم",
        "الزبون",
        "المتعامل",
        "الشريك",
        "المحامي",
        "المحاسب",
        "المهندس",
        "الطبيب",
        "الرئيس",
        "النظام",
        "البرنامج",
        "التطبيق",
        "الموقع",
        "الخدمة",
        "القسم",
        "الإدارة",
        "الادارة",
        "الإدارة القانونية",
        "الادارة القانونية",
        "الإدارة المالية",
        "الإدارة العامة",
        "إدارة الموارد البشرية",
        "الموارد البشرية",
        "الشؤون القانونية",
        "الدائرة",
        "المؤسسة",
        "الجهة",
        "الشركة",
        "المكتب",
        "الفريق",
        "اللجنة",
        "المجلس",
        "الاجتماع",
        "الجميع",
        # English equivalents — measured (planning/07 §10): GLiNER flags
        # "The employee" as PERSON and "system" as ORG on English negatives,
        # exactly the Arabic failure mode.
        "employee",
        "the employee",
        "manager",
        "the manager",
        "supervisor",
        "the supervisor",
        "customer",
        "the customer",
        "client",
        "the client",
        "user",
        "the user",
        "system",
        "the system",
        "application",
        "the application",
        "the program",
        "legal department",
        "the legal department",
        "finance department",
        "hr department",
        "human resources",
        "the company",
        "the team",
        "the committee",
        "the meeting",
    }
)

_ARABIC_TATWEEL = "ـ"
_DIACRITICS = dict.fromkeys(range(0x064B, 0x0653))


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    entity_type: str
    value: str


def normalize(text: str) -> str:
    """Fold tatweel, diacritics and alef variants for stoplist comparison."""
    out = text.replace(_ARABIC_TATWEEL, "").translate(_DIACRITICS).strip()
    out = out.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    return " ".join(out.casefold().split())


def strip_punctuation(value: str) -> str:
    return value.strip(" \t\n\r،,.:؛;!؟?\"'()[]«»")


def has_honorific_head(value: str) -> bool:
    """True when the span opens with a religious honorific (سيدنا محمد)."""
    head = normalize(strip_punctuation(value)).split(" ")
    if not head:
        return False
    first = head[0].lstrip("و")
    return first in {normalize(h) for h in HONORIFIC_HEADS}


def is_role_noun(value: str, stoplist=DEFAULT_ROLE_NOUN_STOPLIST) -> bool:
    """Exact-match (normalized) against the generic role/department stoplist."""
    return normalize(strip_punctuation(value)) in {normalize(s) for s in stoplist}


def suppress(span: Span, stoplist=DEFAULT_ROLE_NOUN_STOPLIST) -> bool:
    if span.entity_type == PERSON and has_honorific_head(span.value):
        return True
    return is_role_noun(span.value, stoplist)


def union_spans(spans) -> list[Span]:
    """Union the two label-set passes by span.

    Identical (start, end, type) triples collapse; a span wholly contained in a
    longer same-type span is dropped so the anonymizer emits one token per
    entity instead of a token nested inside another token's text.
    """
    uniq: dict[tuple[int, int, str], Span] = {}
    for s in spans:
        uniq.setdefault((s.start, s.end, s.entity_type), s)
    kept: list[Span] = []
    for s in sorted(uniq.values(), key=lambda x: (x.start, -(x.end - x.start))):
        if any(
            o.entity_type == s.entity_type and o.start <= s.start and s.end <= o.end and o is not s
            for o in uniq.values()
            if (o.start, o.end) != (s.start, s.end)
        ):
            continue
        kept.append(s)
    return sorted(kept, key=lambda x: (x.start, x.end))


def apply_rules(spans, stoplist=DEFAULT_ROLE_NOUN_STOPLIST) -> list[Span]:
    """Union across label sets, then drop suppressed spans."""
    return [s for s in union_spans(spans) if not suppress(s, stoplist)]
