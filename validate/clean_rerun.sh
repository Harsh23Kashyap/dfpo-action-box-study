#!/bin/bash
# Clean rerun via prt heavy (PROTOCOL.md, Rerun tolerance): new venv without uv cache, then the sealed runner offline.
set -euo pipefail

PKG="$(cd "$(dirname "$0")/.." && pwd)"
TOOLKIT="${PRT_TOOLKIT:-$PKG/../../toolkit}"
CO=$PKG/results/rerun/checkout
OUT=$PKG/results/rerun/clean-1
LOGS=$PKG/results/rerun/logs
HOMEDIR=$PKG/results/rerun/home
PY311=/opt/homebrew/opt/python@3.11/bin/python3.11

stamp() { date -u +%Y-%m-%dT%H:%M:%SZ; }

echo "started $(stamp)"
test ! -e "$OUT"
test ! -e "$CO/environment/.venv"

echo "uv sync start $(stamp)"
( cd "$CO/environment" && /usr/bin/env -i HOME="$HOMEDIR" PATH=/opt/homebrew/bin:/usr/bin:/bin \
    UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never \
    /opt/homebrew/bin/uv sync --frozen --python "$PY311" ) > "$LOGS/uv-sync-fresh.log" 2>&1
echo "uv sync end $(stamp)"

/opt/homebrew/bin/uv pip freeze --python "$CO/environment/.venv/bin/python" > "$LOGS/freeze-fresh.txt"
/opt/homebrew/bin/uv pip freeze --python "$PKG/environment/.venv/bin/python" > "$LOGS/freeze-run1-env.txt"

echo "run start $(stamp)"
set +e
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /usr/bin/env -i HOME="$HOMEDIR" PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PRT_TOOLKIT="$TOOLKIT" \
  "$CO/environment/.venv/bin/python" "$CO/scripts/run_extension.py" --out "$OUT"
rc=$?
set -e
echo "run exit $rc at $(stamp)"
exit $rc
