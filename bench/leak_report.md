# G7 — Anonymization leak benchmark

- **Date**: 2026-09-02 04:39 UTC
- **Gateway commit**: `7793984`
- **Harness**: `conformance/leakbench/` (real ASGI app + recording provider stub)
- **Fixtures**: 88 (63 positive / 25 negative controls)
- **Provider bodies captured**: 88

## Headline

| Metric | Value |
|---|---|
| Leaks (seeded value found on the wire) | **0** |
| Overall recall | **100.0%** |
| False positives (negatives tokenized) | 0 |
| False-positive rate | 0.0% |
| Known gaps carried | 0 |

## Recall by entity type

| Entity type | Fixtures | Detected | Leaked | Recall |
|---|---:|---:|---:|---:|
| `AE_EMIRATES_ID` | 8 | 8 | 0 | 100.0% |
| `API_KEY` | 7 | 7 | 0 | 100.0% |
| `BH_CPR` | 5 | 5 | 0 | 100.0% |
| `EMAIL` | 7 | 7 | 0 | 100.0% |
| `IBAN` | 12 | 12 | 0 | 100.0% |
| `KW_CIVIL_ID` | 5 | 5 | 0 | 100.0% |
| `PHONE` | 8 | 8 | 0 | 100.0% |
| `QA_QID` | 5 | 5 | 0 | 100.0% |
| `SA_NATIONAL_ID` | 6 | 6 | 0 | 100.0% |

## Negative controls (precision proxy)

Near-miss checksums, random digit runs, non-GCC contacts and ordinary prose. A negative that came back tokenized is a false positive.

| Entity type | Fixtures | Left alone | False positives | FP rate |
|---|---:|---:|---:|---:|
| `AE_EMIRATES_ID` | 2 | 2 | 0 | 0.0% |
| `API_KEY` | 2 | 2 | 0 | 0.0% |
| `BH_CPR` | 1 | 1 | 0 | 0.0% |
| `EMAIL` | 1 | 1 | 0 | 0.0% |
| `IBAN` | 3 | 3 | 0 | 0.0% |
| `KW_CIVIL_ID` | 2 | 2 | 0 | 0.0% |
| `PHONE` | 2 | 2 | 0 | 0.0% |
| `PROSE` | 3 | 3 | 0 | 0.0% |
| `QA_QID` | 1 | 1 | 0 | 0.0% |
| `RANDOM_DIGITS` | 6 | 6 | 0 | 0.0% |
| `SA_NATIONAL_ID` | 2 | 2 | 0 | 0.0% |

## Leaks

None. No seeded positive value appeared in any captured provider-bound body in this run.

## Known gaps

None recorded in this run — every positive fixture is detected and every negative control is left alone.

## Methodology

**Leak definition.** A leak is the *exact seeded string* appearing anywhere in
any provider-bound request body captured by the recording stub — messages,
tool-call arguments, tool results, or any other field. Bodies are searched in
both JSON renderings (`ensure_ascii` on and off) and as a raw `repr`, so an
Arabic-Indic value escaped to `\uXXXX` on the wire still counts as a leak. For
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


---

Regenerate with `uv run python -m pytest conformance/tests/test_leakbench.py -q`.
