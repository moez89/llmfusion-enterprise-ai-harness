"""GLiNER NER sidecar for the LLM Fusion gateway.

Standalone service — it is NOT part of the root uv project and must never be
imported by gateway code. `rules` is importable without torch/gliner so the
post-model rules can be unit-tested in CI.
"""
