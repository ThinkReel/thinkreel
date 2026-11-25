#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
command -v uv >/dev/null || { echo "请先安装 uv: https://docs.astral.sh/uv/getting-started/installation/" >&2; exit 1; }
uv sync --project "$ROOT" --frozen --python "${PYTHON:-python3.12}" "$@"
