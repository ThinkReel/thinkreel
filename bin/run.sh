#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
if [[ -f "$ROOT/.env" ]]; then
  set -a
  source "$ROOT/.env"
  set +a
fi
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export DATA_DIR="${DATA_DIR:-$ROOT/data}"
export CONFIG="${CONFIG:-$ROOT/config/studio.yaml}"
exec "$ROOT/.venv/bin/python" -m uvicorn app.server.bootstrap:create_app --factory --host "${HOST:-127.0.0.1}" --port "${PORT:-${AGENT_SERVER_PORT:-8000}}" --workers 1
