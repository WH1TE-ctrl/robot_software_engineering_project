#!/usr/bin/env bash
set -euo pipefail

# Run this script inside Ubuntu WSL, not Windows PowerShell.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "[setup] Project root: $PROJECT_ROOT"
echo "[setup] Python: $(python3 --version)"

if [ ! -d ".venv" ]; then
  echo "[setup] Creating Python virtual environment at .venv"
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

mkdir -p outputs/logs outputs/videos outputs/figures outputs/reports

if command -v dos2unix >/dev/null 2>&1; then
  echo "[setup] Normalizing shell script line endings (CRLF -> LF)"
  dos2unix scripts/*.sh 2>/dev/null || true
else
  echo "[setup] Tip: install dos2unix if scripts fail with 'pipefail: invalid option name'"
  echo "[setup]       sudo apt install -y dos2unix && dos2unix scripts/*.sh"
fi

echo "[setup] Done."
echo "[setup] Activate with: source .venv/bin/activate"
echo "[setup] Verify with: bash scripts/verify_environment.sh"
