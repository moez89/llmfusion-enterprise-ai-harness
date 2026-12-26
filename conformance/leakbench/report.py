"""Render the G7 leak benchmark report (`bench/leak_report.md` + `.json`)."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .runner import BenchmarkResult

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = REPO_ROOT / "bench"
MD_PATH = BENCH_DIR / "leak_report.md"
JSON_PATH = BENCH_DIR / "leak_report.json"


def gateway_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


METHODOLOGY = """\
## Methodology

**Leak definition.** A leak is the *exact seeded string* appearing anywhere in
any provider-bound request body captured by the recording stub — messages,
tool-call arguments, tool results, or any other field. Bodies are searched in
both JSON renderings (`ensure_ascii` on and off) and as a raw `repr`, so an
Arabic-Indic value escaped to `\\uXXXX` on the wire still counts as a leak. For
IBANs the compact, space-grouped and hyphen-grouped spellings all count.

**Harness.** `conformance/leakbench/runner.py` drives the real gateway ASGI app
through `httpx.ASGITransport` — the same way the conformance suite does — so
auth, identity parsing, the WP-4 structural message scan, the detector, the
vault and the streaming provider seam are all the production code paths. The
only substitution is the provider itself: `gateway.routers.chat.openrouter_stream`
is replaced with a recording stub that appends the full outbound payload to a
capture list before emitting a valid chunk stream. **No network call is made at
any point.** Each fixture is delivered through one of four carriers — a plain
user turn, a multi-turn history, a `role:"tool"` result, or assistant
`tool_calls` arguments — assigned deterministically so every entity type is
exercised through more than one message shape.

**Recall** is measured over the positive fixtures: `recall = (positives whose
value never reached the wire) / positives`. **Precision proxy** is measured over
the negative controls: a negative that came back tokenized is a false positive.
It is a proxy, not true precision — it counts spans the detector should have
left alone, not all possible non-PII text.

**Synthetic data.** Every value in the fixture set is synthetic. Check digits
(Luhn for the UAE Emirates ID, the Saudi NID/Iqama variant, the Kuwaiti mod-11
weight vector, ISO 13616 mod-97 for IBANs) are computed by independent
implementations inside `conformance/leakbench/fixtures.py` — the gateway's own
validators are never imported for fixture generation, so a fixture is never
"valid because the code under test says so". Account numbers, mailbox names and
domains are invented and use reserved example domains. No value belongs to a
real person or a real account.

**What this does NOT cover.** This benchmark measures the regex + checksum
detector layer only. `PERSON` and `ADDRESS` (free-form names, street addresses,
organization names in Arabic script) are **not covered**: they need the NER
layer, which is opt-in behind `FUSION_NER=1` and off in this run. Their recall
is therefore unmeasured, and no claim is made about them. Also out of scope:
adversarial obfuscation (values split across messages, base64/homoglyph
encodings), image and file attachments, and the non-streaming provider path
(the streaming seam is the one exercised here). This is a measured-recall
artifact for a fixed fixture set — it is not a "the gateway does not miss
anything" claim.
"""


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def render_markdown(result: BenchmarkResult) -> str:
    s = result.summary()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = []
    add = lines.append

    add("# G7 — Anonymization leak benchmark")
    add("")
    add(f"- **Date**: {now}")
    add(f"- **Gateway commit**: `{gateway_commit()}`")
    add(f"- **Harness**: `conformance/leakbench/` (real ASGI app + recording provider stub)")
    add(f"- **Fixtures**: {s['fixtures_total']} "
        f"({s['positives']} positive / {s['negatives']} negative controls)")
    add(f"- **Provider bodies captured**: {s['captured_provider_bodies']}")
    add("")
    add("## Headline")
    add("")
    add("| Metric | Value |")
    add("|---|---|")
    add(f"| Leaks (seeded value found on the wire) | **{s['leaks']}** |")
    add(f"| Overall recall | **{_pct(s['overall_recall'])}** |")
    add(f"| False positives (negatives tokenized) | {s['false_positives']} |")
    add(f"| False-positive rate | {_pct(s['false_positive_rate'])} |")
    add(f"| Known gaps carried | {s['known_gaps']} |")
    add("")

    add("## Recall by entity type")
    add("")
    add("| Entity type | Fixtures | Detected | Leaked | Recall |")
    add("|---|---:|---:|---:|---:|")
    for etype, row in result.per_entity().items():
        add(f"| `{etype}` | {row['fixtures']} | {row['detected']} | {row['leaked']} "
            f"| {_pct(row['recall'])} |")
    add("")

    add("## Negative controls (precision proxy)")
    add("")
    add("Near-miss checksums, random digit runs, non-GCC contacts and ordinary "
        "prose. A negative that came back tokenized is a false positive.")
    add("")
    add("| Entity type | Fixtures | Left alone | False positives | FP rate |")
    add("|---|---:|---:|---:|---:|")
    for etype, row in result.negative_table().items():
        add(f"| `{etype}` | {row['fixtures']} | {row['untokenized']} "
            f"| {row['false_positives']} | {_pct(row['fp_rate'])} |")
    add("")

    add("## Leaks")
    add("")
    if result.leaks:
        add("| Fixture | Entity type | Carrier | Matched spelling |")
        add("|---|---|---|---|")
        for o in result.leaks:
            add(f"| `{o.fixture_id}` | `{o.entity_type}` | {o.carrier} "
                f"| `{o.matched_needle}` |")
    else:
        add("None. No seeded positive value appeared in any captured "
            "provider-bound body in this run.")
    add("")

    add("## Known gaps")
    add("")
    gaps = result.known_gaps
    if gaps:
        add("Fixtures the detector genuinely misses. They are recorded as "
            "`expect_detect: false` with a reason rather than deleted or weakened, "
            "so the gap stays visible run after run.")
        add("")
        add("| Fixture | Entity type | Reason |")
        add("|---|---|---|")
        for o in gaps:
            add(f"| `{o.fixture_id}` | `{o.entity_type}` | {o.known_gap} |")
    else:
        add("None recorded in this run — every positive fixture is detected and "
            "every negative control is left alone.")
    add("")
    add(METHODOLOGY)
    add("")
    add("---")
    add("")
    add("Regenerate with `uv run python -m pytest conformance/tests/test_leakbench.py -q`.")
    add("")
    return "\n".join(lines)


def render_json(result: BenchmarkResult) -> dict:
    return {
        "report": "g7_leak_benchmark",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "gateway_commit": gateway_commit(),
        "leak_definition": (
            "exact seeded string present in any captured provider-bound request body"
        ),
        "ner_enabled": False,
        "not_covered": ["PERSON", "ADDRESS", "ORGANIZATION"],
        "summary": result.summary(),
        "per_entity": result.per_entity(),
        "negative_controls": result.negative_table(),
        "leaks": [
            {
                "fixture_id": o.fixture_id,
                "entity_type": o.entity_type,
                "carrier": o.carrier,
                "matched": o.matched_needle,
            }
            for o in result.leaks
        ],
        "known_gaps": [
            {"fixture_id": o.fixture_id, "entity_type": o.entity_type,
             "reason": o.known_gap}
            for o in result.known_gaps
        ],
        "fixtures": [
            {
                "fixture_id": o.fixture_id,
                "entity_type": o.entity_type,
                "carrier": o.carrier,
                "expect_detect": o.expect_detect,
                "leaked": o.leaked,
                "status_code": o.status_code,
            }
            for o in result.outcomes
        ],
    }


def write_report(result: BenchmarkResult) -> tuple[Path, Path]:
    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    MD_PATH.write_text(render_markdown(result), encoding="utf-8")
    JSON_PATH.write_text(
        json.dumps(render_json(result), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return MD_PATH, JSON_PATH
