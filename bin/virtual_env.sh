#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
if [[ ! -d "$ROOT/.venv" ]]; then
  "${PYTHON:-python3.12}" -m venv "$ROOT/.venv"
fi
echo "激活命令: source \"$ROOT/.venv/bin/activate\""
