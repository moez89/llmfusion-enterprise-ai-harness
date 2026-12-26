"""GLiNER loading + the EN/AR two-pass detection.

Deployment mitigation (planning/07 §6.4): the upstream checkpoint ships only
`pytorch_model.bin`, and `torch.load` duplicates the 1.1 GB state dict at boot
(peak RSS 2831 MB in the spike). gliner 0.2.x has no `low_cpu_mem_usage` /
`use_safetensors` argument — `from_pretrained(**model_kwargs)` forwards to the
model constructor, not to the weight loader. What it DOES do is prefer
`model.safetensors` over `pytorch_model.bin` when both are present in the model
directory, loading it tensor-by-tensor through `safe_open` (no duplicate dict).

So the mitigation is a one-off conversion at image build time
(`python -m ner_service.model --prepare`), writing a safetensors copy into
MODEL_DIR; the service then loads from that directory.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from ner_service.rules import ADDRESS, EMAIL, ORG, PERSON, PHONE, Span, apply_rules

logger = logging.getLogger("fusion.ner")

MODEL_ID = os.getenv("NER_MODEL_ID", "urchade/gliner_multi_pii-v1")
MODEL_DIR = os.getenv("MODEL_DIR", "/models/gliner_multi_pii-v1")
THRESHOLD = float(os.getenv("NER_THRESHOLD", "0.4"))

LABEL_SETS = (
    (
        ("person", "address", "organization", "phone number", "email"),
        {
            "person": PERSON,
            "address": ADDRESS,
            "organization": ORG,
            "phone number": PHONE,
            "email": EMAIL,
        },
    ),
    (
        ("اسم شخص", "عنوان", "منظمة", "رقم هاتف", "بريد إلكتروني"),
        {
            "اسم شخص": PERSON,
            "عنوان": ADDRESS,
            "منظمة": ORG,
            "رقم هاتف": PHONE,
            "بريد إلكتروني": EMAIL,
        },
    ),
)

_model = None


def _source() -> str:
    """Local converted directory when present, else the hub id."""
    path = Path(MODEL_DIR)
    if (path / "gliner_config.json").exists():
        return str(path)
    return MODEL_ID


def load_model():
    global _model
    if _model is not None:
        return _model
    import torch
    from gliner import GLiNER

    torch.set_num_threads(int(os.getenv("NER_TORCH_THREADS", "1")))
    src = _source()
    logger.info("loading GLiNER from %s", src)
    _model = GLiNER.from_pretrained(src)
    _model.eval()
    return _model


def model_loaded() -> bool:
    return _model is not None


def predict(text: str, stoplist=None) -> list[Span]:
    """Both label sets, unioned by span, post-model rules applied."""
    model = load_model()
    raw: list[Span] = []
    for labels, mapping in LABEL_SETS:
        for e in model.predict_entities(text, list(labels), threshold=THRESHOLD):
            mapped = mapping.get(e["label"])
            if mapped:
                raw.append(Span(e["start"], e["end"], mapped, text[e["start"]: e["end"]]))
    if stoplist is None:
        return apply_rules(raw)
    return apply_rules(raw, stoplist)


def prepare(target: str | None = None) -> str:
    """Build-time step: fetch the checkpoint and re-save it as safetensors."""
    from gliner import GLiNER

    target = target or MODEL_DIR
    model = GLiNER.from_pretrained(MODEL_ID)
    Path(target).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(target, safe_serialization=True)  # also writes the tokenizer
    logger.info("model prepared at %s", target)
    return target


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    prepare()
