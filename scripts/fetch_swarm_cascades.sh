#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Clones the Free Systems lab's swarm-cascades package at the commit the cascade experiment pins.
# information_cascades/lab_package.py then checks the sha256 of every .py file in its code/ folder.
set -euo pipefail
DEST="${1:-../swarm-cascades}"
COMMIT=60f6287
git clone -q https://github.com/danmckinleythompson/swarm-cascades.git "$DEST"
git -C "$DEST" checkout -q "$COMMIT"
echo "export FS_THEIR_CODE=$(cd "$DEST/code" && pwd)"
