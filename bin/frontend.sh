#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

set -euo pipefail
ROOT="$(dirname "$(dirname "$(realpath "$0")")")"
npm --prefix "$ROOT/frontend" ci
npm --prefix "$ROOT/frontend" run "${1:-build}"
