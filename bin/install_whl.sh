#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo "用法: bash bin/install_whl.sh /path/to/thinkreel.whl" >&2
  exit 2
fi
uv pip install --python "$ROOT/.venv/bin/python" "$1"
