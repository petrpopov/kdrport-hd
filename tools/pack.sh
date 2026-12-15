#!/usr/bin/env bash
# Все три игры анализируются вместе: состав общих слоёв зависит от каждой.
set -euo pipefail
exec python3 "$(dirname "$0")/manifest.py" "$@"
