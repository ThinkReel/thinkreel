# syntax=docker/dockerfile:1
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

FROM node:22-bookworm-slim@sha256:e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS builder
COPY --from=ghcr.io/astral-sh/uv:0.9.18@sha256:5713fa8217f92b80223bc83aac7db36ec80a84437dbc0d04bbc659cae030d8c9 /uv /usr/local/bin/uv
WORKDIR /src
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy
ARG EXTRAS=object-storage
COPY pyproject.toml uv.lock ./
RUN set -eu; set --; for extra in $EXTRAS; do set -- "$@" --extra "$extra"; done; \
    uv sync --frozen --no-dev --no-install-project "$@"
COPY app/ app/
COPY config/ config/
COPY sql/ sql/
COPY examples/sql/ examples/sql/
COPY LICENSE LICENSE.commercial.md THIRD_PARTY_NOTICES.md ./
COPY --from=frontend /src/app/static/ app/static/
RUN uv build --wheel --out-dir /wheels && uv pip install --python /opt/venv/bin/python --no-deps /wheels/*.whl

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS runtime
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=30 update \
    && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=30 install -y --no-install-recommends ffmpeg fonts-noto-cjk ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 thinkreel && useradd --uid 10001 --gid thinkreel --create-home thinkreel \
    && mkdir -p /data /opt/thinkreel && chown thinkreel:thinkreel /data /opt/thinkreel
COPY --from=builder /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    DATA_DIR=/data CONFIG=/opt/venv/config/studio.yaml MODE=mock
WORKDIR /opt/thinkreel
USER thinkreel
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=4 \
    CMD python -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/health', data=b'{}', headers={'Content-Type':'application/json'}), timeout=4)"
CMD ["python", "-m", "uvicorn", "app.server.bootstrap:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
