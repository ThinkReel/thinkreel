#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
uv lock --project "$ROOT"
uv export --project "$ROOT" --frozen --no-emit-project --no-header --output-file "$ROOT/requirements.lock" >/dev/null
uv export --project "$ROOT" --frozen --all-extras --no-emit-project --no-header --output-file "$ROOT/requirements-extras.lock" >/dev/null
