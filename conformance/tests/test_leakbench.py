"""G7 — anonymization leak benchmark (planning/03 §G7, WP-8).

Runs the whole seeded fixture set through the REAL gateway ASGI app with a
recording provider stub, asserts that no seeded positive value ever reaches a
provider-bound body, and writes the deliverable report to `bench/leak_report.md`
and `bench/leak_report.json`.

No network: the provider seam is replaced in-process (see
`conformance/leakbench/runner.py`). Whole-suite runtime target < 60s.
"""

import json

import pytest

from conformance.leakbench import fixtures as fx
from conformance.leakbench.report import JSON_PATH, MD_PATH, write_report
from conformance.leakbench.runner import run_benchmark


@pytest.fixture(scope="module")
def fixture_set():
    return fx.all_fixtures()


def test_fixture_set_shape(fixture_set):
    """The published artifact needs enough fixtures to be worth publishing."""
    positives = fx.positives(fixture_set)
    negatives = fx.negatives(fixture_set)
    assert len(positives) >= 60, f"only {len(positives)} positive fixtures"
    assert len(negatives) >= 20, f"only {len(negatives)} negative fixtures"
    assert len({f.id for f in fixture_set}) == len(fixture_set), "duplicate fixture ids"
    for f in fixture_set:
        assert "{value}" in f.context_template, f.id
        assert f.value, f.id
        assert f.carrier in fx.CARRIERS, f.id
    # every carrier is actually exercised
    assert {f.carrier for f in fixture_set} == set(fx.CARRIERS)
    # the GCC + universal set the plan calls for is present
    covered = {f.entity_type for f in positives}
    assert {
        "AE_EMIRATES_ID", "SA_NATIONAL_ID", "QA_QID", "KW_CIVIL_ID", "BH_CPR",
        "IBAN", "EMAIL", "PHONE", "API_KEY",
    } <= covered


def test_check_digits_are_independently_computed():
    """Fixture generation must not lean on the validators under test."""
    import ast

    tree = ast.parse(open(fx.__file__, encoding="utf-8").read())
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(m.startswith("gateway") for m in imported), imported
    # spot-check the independent implementations against known-good arithmetic
    assert fx.luhn_check_digit("7841990123456") in "0123456789"
    assert fx.iban_check_digits("GB", "NWBK60161331926819") == "29"
    assert len(fx.ae_emirates_id("19901234567")) == 15


@pytest.mark.asyncio
async def test_no_seeded_value_reaches_the_provider(fixture_set):
    """The benchmark itself: zero leaks among expect_detect fixtures."""
    result = await run_benchmark(fixture_set)

    # every request must have been served and captured
    assert result.captured_bodies == len(fixture_set)
    assert all(o.status_code == 200 for o in result.outcomes), [
        (o.fixture_id, o.status_code) for o in result.outcomes if o.status_code != 200
    ]

    leaks = [(o.fixture_id, o.entity_type, o.carrier, o.matched_needle)
             for o in result.leaks]
    assert leaks == [], f"seeded values reached the provider: {leaks}"

    # write the deliverable report from this very run
    md_path, json_path = write_report(result)
    assert md_path == MD_PATH and json_path == JSON_PATH
    assert md_path.exists() and json_path.exists()

    body = md_path.read_text(encoding="utf-8")
    assert "# G7 — Anonymization leak benchmark" in body
    assert "## Recall by entity type" in body
    assert "PERSON" in body and "ADDRESS" in body  # the not-covered statement

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["report"] == "g7_leak_benchmark"
    assert data["summary"]["leaks"] == 0
    assert data["summary"]["overall_recall"] == 1.0
    assert len(data["fixtures"]) == len(fixture_set)
    assert set(data["per_entity"]) <= {f.entity_type for f in fixture_set}


@pytest.mark.asyncio
async def test_negative_controls_are_not_over_tokenized(fixture_set):
    """Precision proxy: near-miss checksums and ordinary prose stay verbatim."""
    result = await run_benchmark(fx.negatives(fixture_set))
    false_positives = [o.fixture_id for o in result.negatives if not o.leaked]
    assert false_positives == [], f"negative controls were tokenized: {false_positives}"
