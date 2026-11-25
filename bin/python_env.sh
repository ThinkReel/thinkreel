#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
PYTHON="${PYTHON:-python3.12}"
"$PYTHON" --version
"$PYTHON" -c 'import sys; assert sys.version_info >= (3,12), "需要 Python 3.12 或更高版本"'
