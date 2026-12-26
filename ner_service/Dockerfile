# NER sidecar. Build context = repo root:
#   docker build -f ner_service/Dockerfile -t fusion-ner .
# On Railway: new service, root directory `ner_service/`, Dockerfile build.
#
# DIGEST-PINNED (resolved 2026-08-25 from docker.io) — tag python:3.10-slim,
# the same base as deploy/fusion/Dockerfile.gateway. Re-resolve with
# deploy/fusion/pin-digests.sh after an intentional bump.
FROM python@sha256:bb5bd66c26727f4f5b5557f24fb6024d57e44c22e6c81bcec522777bad8ac586

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/models/hf \
    MODEL_DIR=/models/gliner_multi_pii-v1 \
    NER_TORCH_THREADS=1

COPY ner_service/requirements.txt ./ner_service/requirements.txt
RUN pip install --no-cache-dir -r ner_service/requirements.txt

COPY ner_service ./ner_service

# Weights baked in at build time: deterministic boot, no first-request download.
# `prepare` re-saves the checkpoint as safetensors so the runtime load goes
# through safe_open instead of torch.load (planning/07 §6.4 peak-RSS mitigation),
# then the raw hub cache (1.1 GB pytorch_model.bin) is dropped from the layer.
RUN python -m ner_service.model && rm -rf /models/hf

EXPOSE 8003
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8003/health').status==200 else 1)"
CMD ["uvicorn", "ner_service.main:app", "--host", "0.0.0.0", "--port", "8003"]
