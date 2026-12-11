FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SLIDEFORGE_HOST=0.0.0.0 \
    SLIDEFORGE_PORT=8000 \
    SLIDEFORGE_DATA_DIR=/var/lib/slideforge/data \
    HOME=/tmp/slideforge-home \
    TMPDIR=/tmp

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       fonts-dejavu-core fonts-liberation libreoffice-impress poppler-utils tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir '.[api,ocr]' \
    && groupadd --system slideforge \
    && useradd --system --gid slideforge --home-dir /nonexistent --shell /usr/sbin/nologin slideforge \
    && mkdir -p /var/lib/slideforge/data /tmp/slideforge-home \
    && chown -R slideforge:slideforge /var/lib/slideforge /tmp/slideforge-home

USER slideforge:slideforge
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["slideforge-api"]
