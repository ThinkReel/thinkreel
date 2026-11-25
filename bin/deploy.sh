#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
case "${1:-}" in
  --no-start) bash "$ROOT/bin/install.sh"; exit 0 ;;
  "") ;;
  *) echo "用法: bash bin/deploy.sh [--no-start]" >&2; exit 2 ;;
esac
bash "$ROOT/bin/install.sh"
export PORT="${PORT:-${AGENT_SERVER_PORT:-8000}}"
exec bash "$ROOT/bin/run.sh"
