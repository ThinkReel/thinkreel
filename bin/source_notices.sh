#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
exec "${PYTHON:-$ROOT/.venv/bin/python}" "$ROOT/scripts/source_notices.py" \
  --author "${SOURCE_AUTHOR:-ThinkReel <thinkreel@163.com>}" \
  --holder "${SOURCE_COPYRIGHT_HOLDER:-ThinkReel}" "$@"
