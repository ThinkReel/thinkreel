#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
# 旧脚本名兼容；工程统一使用 uv.lock。
# Legacy script-name compatibility; the project consistently uses uv.lock.
exec bash "$ROOT/bin/install.sh" "$@"
