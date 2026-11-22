FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5000 \
    HOST=0.0.0.0 \
    FLASK_DEBUG=false \
    MPLBACKEND=Agg \
    PYTHONPATH=/app

WORKDIR /app

# libgomp is required by CPU PyTorch / scientific Python wheels.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install --no-cache-dir \
       --index-url https://download.pytorch.org/whl/cpu \
       --extra-index-url https://pypi.org/simple \
       torch \
    && python -m pip install --no-cache-dir -r requirements.txt "gunicorn>=23,<24"

# The build context is backend/. .dockerignore prevents credentials, local
# environments, caches and logs from entering the image.
COPY . .

RUN mkdir -p /app/chroma_db /app/logs /app/exports /data/huggingface /data/cache \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin trackside \
    && chown -R trackside:trackside /app /data

USER trackside
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4).read()" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "180", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
