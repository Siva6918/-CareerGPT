FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    KMP_DUPLICATE_LIB_OK=TRUE \
    OMP_NUM_THREADS=1 \
    MODELS_DIR=/srv/careergpt/models \
    KERAS_HOME=/tmp/keras_home \
    HF_HOME=/tmp/hf_home

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgomp1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN pip install --upgrade pip \
    && pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r /app/requirements.txt

RUN groupadd -r careergpt && useradd -r -g careergpt -m -d /home/careergpt careergpt \
    && mkdir -p /srv/careergpt/models /tmp/keras_home /tmp/hf_home \
    && chown -R careergpt:careergpt /app /srv/careergpt /tmp/keras_home /tmp/hf_home

COPY --chown=careergpt:careergpt . /app
RUN chmod +x /app/entrypoint.sh

USER careergpt

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/api/health', timeout=4)" || exit 1

CMD ["bash", "/app/entrypoint.sh"]
