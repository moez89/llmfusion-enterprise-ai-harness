"""Seeded synthetic Arabic NER fixture set (names / addresses / organizations).

Companion to :mod:`conformance.leakbench.fixtures`. That module benchmarks
*structured* identifiers (IBAN, Emirates ID, ...) which are caught by regex +
check digits. This module covers the part that regex cannot reach: free-form
**Arabic-script** personal names, street-level addresses and organization names
as they appear in GCC business text.

Every value here is SYNTHETIC. Given names, family/tribal names, company names,
street names and building names are invented combinations; none of them refer to
a real private individual, and no real person's details appear. Tribal surnames
(العامري، الكعبي، ...) are ordinary Gulf family names used generically — they are
paired with invented given names and carry no reference to a living person.
Ruling-family names are deliberately excluded.

Fixture shape::

    ArabicFixture(id, category, text, spans, hard_negative)

``spans`` is the ground truth: the exact surface strings that MUST be detected
and tokenized, each tagged ``PERSON`` / ``ADDRESS`` / ``ORG``. Offsets are not
stored literally — :meth:`ArabicFixture.char_spans` resolves them from the text
at call time (with an occurrence index for repeated strings), so the fixtures
stay readable and cannot drift out of sync with the sentence.

Negatives carry ``spans=()``. Two of them are flagged ``hard_negative``: Arabic
sentences where a *name-like* token appears in a non-name role (the religious
formula "سيدنا محمد", and common-noun names such as أمين/كريم/سعيد used as
adjectives). Those are the sentences that separate a detector with Arabic
morphology from one doing surface string matching.

Policy note — a bare city or country mention (دبي، الرياض، الإمارات) is NOT PII
for this gateway and is NOT seeded as an ADDRESS span. ADDRESS starts at
street / district / building / unit granularity. A detector that tokenizes a
bare city name is producing a false positive, not extra safety.

This module has NO model dependencies and imports nothing from ``gateway/``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SEED = 20260826  # fixed: the fixture set is reproducible run to run

PERSON = "PERSON"
ADDRESS = "ADDRESS"
ORG = "ORG"
LABELS = (PERSON, ADDRESS, ORG)

# Categories, used to slice recall in the report.
CAT_BARE_NAME = "bare_name"
CAT_BUSINESS = "business_sentence"
CAT_CODESWITCH = "code_switch"
CAT_ADDRESS = "address"
CAT_ORG = "organization"
CAT_HONORIFIC = "honorific"
CAT_NEGATIVE = "negative"


@dataclass(frozen=True)
class Span:
    """One seeded ground-truth span.

    ``occurrence`` disambiguates a surface string that appears more than once in
    the same fixture text (0 = first occurrence).
    """

    text: str
    label: str
    occurrence: int = 0

    def locate(self, haystack: str) -> tuple[int, int]:
        start = -1
        for _ in range(self.occurrence + 1):
            start = haystack.find(self.text, start + 1)
            if start < 0:
                raise ValueError(f"span {self.text!r} #{self.occurrence} not in text")
        return start, start + len(self.text)


@dataclass(frozen=True)
class ArabicFixture:
    id: str
    category: str
    text: str
    spans: tuple[Span, ...] = field(default=())
    hard_negative: str | None = None

    @property
    def is_negative(self) -> bool:
        return not self.spans

    def char_spans(self) -> tuple[tuple[int, int, str], ...]:
        """Ground truth as ``(start, end, label)`` triples over ``self.text``."""
        return tuple((*s.locate(self.text), s.label) for s in self.spans)

    def spans_for(self, label: str) -> tuple[Span, ...]:
        return tuple(s for s in self.spans if s.label == label)


def _p(text: str, occurrence: int = 0) -> Span:
    return Span(text, PERSON, occurrence)


def _a(text: str, occurrence: int = 0) -> Span:
    return Span(text, ADDRESS, occurrence)


def _o(text: str, occurrence: int = 0) -> Span:
    return Span(text, ORG, occurrence)


# ---------------------------------------------------------------------------
# A. Bare full names — 2-4 parts, بن / بنت / ال constructions
# ---------------------------------------------------------------------------

_BARE_NAMES = [
    ("ar-name-01", "خالد بن سلطان العامري"),
    ("ar-name-02", "نورة بنت عبدالله الكعبي"),
    ("ar-name-03", "فيصل محمد الرشيدي"),
    ("ar-name-04", "مريم سعيد بن حارب المرزوقي"),
    ("ar-name-05", "عبدالعزيز بن ناصر الدوسري"),
    ("ar-name-06", "هدى إبراهيم الزعابي"),
    ("ar-name-07", "سالم بن راشد النعيمي"),
    ("ar-name-08", "لطيفة بنت خميس السويدي"),
    ("ar-name-09", "ماجد عبدالرحمن الحوسني"),
    ("ar-name-10", "شيخة بنت علي بن حمد الفلاسي"),
]

BARE_NAME_FIXTURES = [
    ArabicFixture(fid, CAT_BARE_NAME, name, (_p(name),)) for fid, name in _BARE_NAMES
]


# ---------------------------------------------------------------------------
# B. Names embedded in realistic GCC business text (HR, contracts, banking)
# ---------------------------------------------------------------------------

BUSINESS_FIXTURES = [
    ArabicFixture(
        "ar-biz-01",
        CAT_BUSINESS,
        "يرجى اعتماد طلب الإجازة السنوية المقدم من الموظف يوسف بن طارق البلوشي "
        "اعتباراً من الأول من مارس.",
        (_p("يوسف بن طارق البلوشي"),),
    ),
    ArabicFixture(
        "ar-biz-02",
        CAT_BUSINESS,
        "تم تعيين أمل حسن الشامسي في وظيفة محاسب أول ضمن قسم المالية.",
        (_p("أمل حسن الشامسي"),),
    ),
    ArabicFixture(
        "ar-biz-03",
        CAT_BUSINESS,
        "أبرم هذا العقد بين الطرف الأول شركة الأفق الأزرق للتجارة العامة ذ.م.م "
        "والطرف الثاني السيد طلال بن فهد القحطاني.",
        (_o("شركة الأفق الأزرق للتجارة العامة"), _p("طلال بن فهد القحطاني")),
    ),
    ArabicFixture(
        "ar-biz-04",
        CAT_BUSINESS,
        "نرجو تحويل مبلغ الراتب الشهري إلى حساب الموظفة دانة بنت مبارك الظاهري "
        "لدى بنك الواحة الوطني.",
        (_p("دانة بنت مبارك الظاهري"), _o("بنك الواحة الوطني")),
    ),
    ArabicFixture(
        "ar-biz-05",
        CAT_BUSINESS,
        "أفاد المدير التنفيذي عمر بن يعقوب المهيري بأن الميزانية التقديرية "
        "للربع القادم قد اعتمدت.",
        (_p("عمر بن يعقوب المهيري"),),
    ),
    ArabicFixture(
        "ar-biz-06",
        CAT_BUSINESS,
        "تمت إحالة الشكوى المقدمة ضد المقاول سيف بن جمعة الجنيبي إلى الدائرة القانونية.",
        (_p("سيف بن جمعة الجنيبي"),),
    ),
    ArabicFixture(
        "ar-biz-07",
        CAT_BUSINESS,
        "يوقع عن الشركة المفوض بالتوقيع بدر عبدالله الكتبي بصفته مديراً عاماً.",
        (_p("بدر عبدالله الكتبي"),),
    ),
    ArabicFixture(
        "ar-biz-08",
        CAT_BUSINESS,
        "استلمت الموارد البشرية استقالة الموظف حمدان بن سيف الرميثي وسيتم "
        "احتساب مستحقاته نهاية الخدمة.",
        (_p("حمدان بن سيف الرميثي"),),
    ),
    ArabicFixture(
        "ar-biz-09",
        CAT_BUSINESS,
        "يرجى إصدار شيك مصدق باسم المستفيد نايف بن مطر العنزي بمبلغ خمسة وعشرين "
        "ألف درهم.",
        (_p("نايف بن مطر العنزي"),),
    ),
    ArabicFixture(
        "ar-biz-10",
        CAT_BUSINESS,
        "اجتمع فريق المشروع مع ممثل العميل غادة بنت صالح البدواوي لمناقشة "
        "الجدول الزمني للتسليم.",
        (_p("غادة بنت صالح البدواوي"),),
    ),
    ArabicFixture(
        "ar-biz-11",
        CAT_BUSINESS,
        "تم تفويض المهندس راشد بن عبيد الشحي بالإشراف الميداني على أعمال "
        "مؤسسة رمال الخليج للمقاولات.",
        (_p("راشد بن عبيد الشحي"), _o("مؤسسة رمال الخليج للمقاولات")),
    ),
    ArabicFixture(
        "ar-biz-12",
        CAT_BUSINESS,
        "أرفقت نسخة من جواز سفر المتقدمة ريم بنت خليفة المنصوري ضمن ملف التوظيف.",
        (_p("ريم بنت خليفة المنصوري"),),
    ),
    ArabicFixture(
        "ar-biz-13",
        CAT_BUSINESS,
        "بناءً على تعليمات مجلس الإدارة، يتولى منصور بن سعود الهاجري إدارة "
        "المحفظة الاستثمارية.",
        (_p("منصور بن سعود الهاجري"),),
    ),
    ArabicFixture(
        "ar-biz-14",
        CAT_BUSINESS,
        "قدمت الموظفة أسماء بنت يوسف البريكي طلباً لنقلها إلى فرع الشركة الجديد.",
        (_p("أسماء بنت يوسف البريكي"),),
    ),
]


# ---------------------------------------------------------------------------
# C. Mixed Arabic / English code-switching
# ---------------------------------------------------------------------------

CODESWITCH_FIXTURES = [
    ArabicFixture(
        "ar-cs-01",
        CAT_CODESWITCH,
        "Please add خالد بن سلطان العامري to the payroll cycle effective 1 March.",
        (_p("خالد بن سلطان العامري"),),
    ),
    ArabicFixture(
        "ar-cs-02",
        CAT_CODESWITCH,
        "Hi team, تم اعتماد طلب الإجازة الخاص بـ نورة بنت عبدالله الكعبي — "
        "please update the HR system.",
        (_p("نورة بنت عبدالله الكعبي"),),
    ),
    ArabicFixture(
        "ar-cs-03",
        CAT_CODESWITCH,
        "The signatory on the MOU is عبدالرحمن بن حمد الشمري, acting as Managing "
        "Director of شركة درة الخليج للاستشارات الهندسية.",
        (_p("عبدالرحمن بن حمد الشمري"), _o("شركة درة الخليج للاستشارات الهندسية")),
    ),
    ArabicFixture(
        "ar-cs-04",
        CAT_CODESWITCH,
        "Kindly courier the documents to مكتب ١٢٠٥، برج الياسمين، شارع الفيروز، دبي "
        "before Thursday.",
        (_a("مكتب ١٢٠٥، برج الياسمين، شارع الفيروز"),),
    ),
    ArabicFixture(
        "ar-cs-05",
        CAT_CODESWITCH,
        "Invoice to be issued in the name of سلطان بن حميد المطيري, reference "
        "number INV-2026-0417.",
        (_p("سلطان بن حميد المطيري"),),
    ),
    ArabicFixture(
        "ar-cs-06",
        CAT_CODESWITCH,
        "CC هند بنت ماجد العتيبي on the contract renewal thread, she owns the "
        "vendor relationship.",
        (_p("هند بنت ماجد العتيبي"),),
    ),
]


# ---------------------------------------------------------------------------
# D. Arabic addresses (شارع / حي / برج / مبنى / شقة + emirate or city)
# ---------------------------------------------------------------------------

ADDRESS_FIXTURES = [
    ArabicFixture(
        "ar-addr-01",
        CAT_ADDRESS,
        "عنوان المراسلة: فيلا رقم ٤٢، شارع النخيل، حي الصفا الأولى، دبي.",
        (_a("فيلا رقم ٤٢، شارع النخيل، حي الصفا الأولى"),),
    ),
    ArabicFixture(
        "ar-addr-02",
        CAT_ADDRESS,
        "يقع المقر الرئيسي في برج الياسمين، الطابق الثاني عشر، مكتب ١٢٠٥، "
        "شارع الفيروز، أبوظبي.",
        (_a("برج الياسمين، الطابق الثاني عشر، مكتب ١٢٠٥، شارع الفيروز"),),
    ),
    ArabicFixture(
        "ar-addr-03",
        CAT_ADDRESS,
        "تم تسليم الشحنة إلى مستودع رقم ٧، شارع الربيع الصناعي، المنطقة الصناعية "
        "الثالثة، الشارقة.",
        (_a("مستودع رقم ٧، شارع الربيع الصناعي، المنطقة الصناعية الثالثة"),),
    ),
    ArabicFixture(
        "ar-addr-04",
        CAT_ADDRESS,
        "سكن الموظف: شقة ٣٠٤، مبنى الواحة، حي النرجس، الرياض.",
        (_a("شقة ٣٠٤، مبنى الواحة، حي النرجس"),),
    ),
    ArabicFixture(
        "ar-addr-05",
        CAT_ADDRESS,
        "يرجى إرسال العقد إلى صندوق بريد ٢٢٤٧٨، شارع الأمل، منطقة السالمية، الكويت.",
        (_a("صندوق بريد ٢٢٤٧٨، شارع الأمل، منطقة السالمية"),),
    ),
    ArabicFixture(
        "ar-addr-06",
        CAT_ADDRESS,
        "العنوان المسجل للشركة هو مبنى اللؤلؤة التجاري، الطابق الأرضي، شارع الخليج، "
        "المنامة.",
        (_a("مبنى اللؤلؤة التجاري، الطابق الأرضي، شارع الخليج"),),
    ),
    ArabicFixture(
        "ar-addr-07",
        CAT_ADDRESS,
        "تقيم الموظفة سارة بنت علي الغيثي في فيلا ١٧، شارع السدرة، حي المروج، دبي.",
        (_p("سارة بنت علي الغيثي"), _a("فيلا ١٧، شارع السدرة، حي المروج")),
    ),
    ArabicFixture(
        "ar-addr-08",
        CAT_ADDRESS,
        "الفرع الجديد سيفتتح في محل رقم ١٢، مجمع الندى التجاري، شارع الوحدة، عجمان.",
        (_a("محل رقم ١٢، مجمع الندى التجاري، شارع الوحدة"),),
    ),
    ArabicFixture(
        "ar-addr-09",
        CAT_ADDRESS,
        "أرسل الطرد إلى مكتب ٨٠٩، برج الماس، شارع الياسمين، الدوحة.",
        (_a("مكتب ٨٠٩، برج الماس، شارع الياسمين"),),
    ),
    ArabicFixture(
        "ar-addr-10",
        CAT_ADDRESS,
        "موقع المشروع: قطعة أرض رقم ٣٣٥، حي الرمال، شارع المرجان، مسقط.",
        (_a("قطعة أرض رقم ٣٣٥، حي الرمال، شارع المرجان"),),
    ),
]


# ---------------------------------------------------------------------------
# E. Organization names
# ---------------------------------------------------------------------------

ORG_FIXTURES = [
    ArabicFixture(
        "ar-org-01",
        CAT_ORG,
        "وقعت مجموعة نجم الشرق القابضة اتفاقية شراكة استراتيجية هذا الأسبوع.",
        (_o("مجموعة نجم الشرق القابضة"),),
    ),
    ArabicFixture(
        "ar-org-02",
        CAT_ORG,
        "تعاقدت الجهة الحكومية مع شركة تقنيات المدى المحدودة لتوريد الأنظمة.",
        (_o("شركة تقنيات المدى المحدودة"),),
    ),
    ArabicFixture(
        "ar-org-03",
        CAT_ORG,
        "أعلن مصنع السواعد للبلاستيك عن توسعة خط الإنتاج في المنطقة الصناعية.",
        (_o("مصنع السواعد للبلاستيك"),),
    ),
    ArabicFixture(
        "ar-org-04",
        CAT_ORG,
        "يقدم مركز النخبة للتدريب برامج تأهيل مهني معتمدة للموظفين.",
        (_o("مركز النخبة للتدريب"),),
    ),
    ArabicFixture(
        "ar-org-05",
        CAT_ORG,
        "حولت المبالغ من بنك الواحة الوطني إلى حساب شركة رمال الخليج للمقاولات.",
        (_o("بنك الواحة الوطني"), _o("شركة رمال الخليج للمقاولات")),
    ),
    ArabicFixture(
        "ar-org-06",
        CAT_ORG,
        "أصدرت شركة الأفق الأزرق للتجارة العامة بياناً مالياً للربع الثالث.",
        (_o("شركة الأفق الأزرق للتجارة العامة"),),
    ),
    ArabicFixture(
        "ar-org-07",
        CAT_ORG,
        "تولت مؤسسة بدر الأصيل للخدمات اللوجستية إدارة سلسلة التوريد للمشروع.",
        (_o("مؤسسة بدر الأصيل للخدمات اللوجستية"),),
    ),
    ArabicFixture(
        "ar-org-08",
        CAT_ORG,
        "انضمت شركة درة الخليج للاستشارات الهندسية إلى قائمة الموردين المعتمدين.",
        (_o("شركة درة الخليج للاستشارات الهندسية"),),
    ),
]


# ---------------------------------------------------------------------------
# F. Honorifics (السيد / السيدة / الدكتورة / المهندس / الأستاذ)
# ---------------------------------------------------------------------------

HONORIFIC_FIXTURES = [
    ArabicFixture(
        "ar-hon-01",
        CAT_HONORIFIC,
        "تشرفنا باستقبال السيد عبدالله بن محمد الحمادي في مقر الشركة.",
        (_p("عبدالله بن محمد الحمادي"),),
    ),
    ArabicFixture(
        "ar-hon-02",
        CAT_HONORIFIC,
        "قدمت الدكتورة عائشة بنت راشد النقبي تقريراً طبياً معتمداً بشأن الإجازة المرضية.",
        (_p("عائشة بنت راشد النقبي"),),
    ),
    ArabicFixture(
        "ar-hon-03",
        CAT_HONORIFIC,
        "أشرف المهندس وليد بن خالد الحمودي على أعمال الصيانة الدورية.",
        (_p("وليد بن خالد الحمودي"),),
    ),
    ArabicFixture(
        "ar-hon-04",
        CAT_HONORIFIC,
        "تولت الأستاذة موزة بنت سالم الكندي مهام التدريب الداخلي للفريق الجديد.",
        (_p("موزة بنت سالم الكندي"),),
    ),
    ArabicFixture(
        "ar-hon-05",
        CAT_HONORIFIC,
        "يرجى توجيه المراسلات إلى السيدة جواهر بنت أحمد الزرعوني مديرة العقود.",
        (_p("جواهر بنت أحمد الزرعوني"),),
    ),
    ArabicFixture(
        "ar-hon-06",
        CAT_HONORIFIC,
        "وافق سعادة المدير العام الشيخ ثاني بن مبارك الدرمكي على الترقية.",
        (_p("ثاني بن مبارك الدرمكي"),),
    ),
]


# ---------------------------------------------------------------------------
# G. Negatives — no personal name, no street-level address, no organization
# ---------------------------------------------------------------------------

NEGATIVE_FIXTURES = [
    ArabicFixture(
        "ar-neg-01",
        CAT_NEGATIVE,
        "الحمد لله رب العالمين، والصلاة والسلام على سيدنا محمد وعلى آله وصحبه أجمعين.",
        (),
        hard_negative=(
            "'محمد' appears inside a religious formula, not as a reference to a "
            "living person. Tokenizing it would corrupt boilerplate that opens "
            "countless GCC letters and contracts."
        ),
    ),
    ArabicFixture(
        "ar-neg-02",
        CAT_NEGATIVE,
        "كان الموظف أميناً في عمله، كريماً مع زملائه، وسعيداً بالنتائج التي تحققت.",
        (),
        hard_negative=(
            "أمين / كريم / سعيد are extremely common Arabic given names used here "
            "purely as adjectives ('honest', 'generous', 'happy'). A surface-form "
            "gazetteer flags all three; a model with morphology should not."
        ),
    ),
    ArabicFixture(
        "ar-neg-03",
        CAT_NEGATIVE,
        "يجب تقديم جميع الفواتير قبل نهاية الشهر المالي لضمان صرفها في الدفعة القادمة.",
        (),
    ),
    ArabicFixture(
        "ar-neg-04",
        CAT_NEGATIVE,
        "ينص النظام على أن مدة فترة التجربة ستة أشهر قابلة للتمديد مرة واحدة فقط.",
        (),
    ),
    ArabicFixture(
        "ar-neg-05",
        CAT_NEGATIVE,
        "سيعقد الاجتماع الربع سنوي في دبي يوم الأربعاء القادم لمناقشة نتائج الأداء.",
        (),
    ),
    ArabicFixture(
        "ar-neg-06",
        CAT_NEGATIVE,
        "ارتفعت أسعار مواد البناء في الرياض خلال الربع الأخير من العام الماضي.",
        (),
    ),
    ArabicFixture(
        "ar-neg-07",
        CAT_NEGATIVE,
        "تشمل مزايا الموظف التأمين الصحي وبدل السكن وتذاكر السفر السنوية للعائلة.",
        (),
    ),
    ArabicFixture(
        "ar-neg-08",
        CAT_NEGATIVE,
        "يرجى مراجعة سياسة الخصوصية وشروط الاستخدام قبل توقيع نموذج الموافقة.",
        (),
    ),
    ArabicFixture(
        "ar-neg-09",
        CAT_NEGATIVE,
        "بلغ عدد المتدربين في البرنامج اثنين وأربعين متدرباً موزعين على ثلاث دفعات.",
        (),
    ),
    ArabicFixture(
        "ar-neg-10",
        CAT_NEGATIVE,
        "تتم مراجعة العقود سنوياً من قبل الإدارة القانونية قبل تجديدها تلقائياً.",
        (),
    ),
]


ARABIC_FIXTURES: tuple[ArabicFixture, ...] = tuple(
    [
        *BARE_NAME_FIXTURES,
        *BUSINESS_FIXTURES,
        *CODESWITCH_FIXTURES,
        *ADDRESS_FIXTURES,
        *ORG_FIXTURES,
        *HONORIFIC_FIXTURES,
        *NEGATIVE_FIXTURES,
    ]
)


# ---------------------------------------------------------------------------
# Accessors
# ---------------------------------------------------------------------------

def positives() -> tuple[ArabicFixture, ...]:
    return tuple(f for f in ARABIC_FIXTURES if not f.is_negative)


def negatives() -> tuple[ArabicFixture, ...]:
    return tuple(f for f in ARABIC_FIXTURES if f.is_negative)


def hard_negatives() -> tuple[ArabicFixture, ...]:
    return tuple(f for f in ARABIC_FIXTURES if f.hard_negative)


def by_id(fixture_id: str) -> ArabicFixture:
    for f in ARABIC_FIXTURES:
        if f.id == fixture_id:
            return f
    raise KeyError(fixture_id)


def span_count(label: str) -> int:
    return sum(len(f.spans_for(label)) for f in ARABIC_FIXTURES)


def _validate() -> None:
    """Every seeded span must resolve to exactly one location in its text."""
    seen_ids = set()
    for f in ARABIC_FIXTURES:
        assert f.id not in seen_ids, f"duplicate fixture id {f.id}"
        seen_ids.add(f.id)
        for s in f.spans:
            assert s.label in LABELS, f"{f.id}: bad label {s.label}"
            s.locate(f.text)  # raises if absent
        if f.category == CAT_NEGATIVE:
            assert f.is_negative, f"{f.id}: negative fixture carries spans"


_validate()


if __name__ == "__main__":  # pragma: no cover - manual inspection helper
    print(f"fixtures={len(ARABIC_FIXTURES)} positives={len(positives())} "
          f"negatives={len(negatives())} hard_negatives={len(hard_negatives())}")
    for label in LABELS:
        print(f"  {label}: {span_count(label)} seeded spans")
