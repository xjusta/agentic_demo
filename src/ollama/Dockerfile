# Why this file exists: the upstream ollama image stores models under /root/.ollama, which a
# non-root user cannot write. We add one directory owned by uid 1000 and point OLLAMA_MODELS at
# it. A fresh named volume mounted there inherits this ownership, so no root is needed at runtime.
# blobs/ and manifests-v2/ must exist too (not the old manifests/, which Ollama 0.40 migrates and
# deletes): the running server mounts the volume read-only and exits
# if it cannot find (or create) them, which on a brand-new volume is before any model is pulled.
# ollama/ollama:0.40.2
FROM ollama/ollama@sha256:b86366bb528bbf7f1424435d165028497a5b69bf6ddb4fa5a87102e2b79f44fb
RUN mkdir -p /models/blobs /models/manifests-v2 && chown -R 1000:1000 /models
ENV OLLAMA_MODELS=/models
