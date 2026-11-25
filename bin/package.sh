#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
npm --prefix "$ROOT/frontend" ci
npm --prefix "$ROOT/frontend" run build
# setuptools 会复用 build/lib，删除源码模块后必须清除旧的生成文件。
# setuptools reuses build/lib; clear stale generated files after deleting source modules.
"${PYTHON:-$ROOT/.venv/bin/python}" -c 'import shutil, sys; shutil.rmtree(sys.argv[1], ignore_errors=True)' "$ROOT/build"
uv build --project "$ROOT" --wheel --out-dir "$ROOT/dist"
