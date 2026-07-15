#!/usr/bin/env bash
set -euo pipefail

# Run this script inside Ubuntu WSL, not Windows PowerShell.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

echo "[verify] Project root: $PROJECT_ROOT"
echo "[verify] Python executable: $(command -v python)"
python --version

python - <<'PY'
import importlib
import platform
import sys

packages = [
    "numpy",
    "scipy",
    "yaml",
    "pandas",
    "matplotlib",
    "cv2",
    "pytest",
]

print(f"[verify] Platform: {platform.platform()}")
print(f"[verify] Python: {sys.version.split()[0]}")

missing = []
for name in packages:
    try:
        module = importlib.import_module(name)
        version = getattr(module, "__version__", "unknown")
        print(f"[verify] OK {name}: {version}")
    except Exception as exc:
        missing.append((name, str(exc)))
        print(f"[verify] MISSING {name}: {exc}")

try:
    mujoco = importlib.import_module("mujoco")
    print(f"[verify] OK mujoco: {getattr(mujoco, '__version__', 'unknown')}")
except Exception as exc:
    missing.append(("mujoco", str(exc)))
    print(f"[verify] MISSING mujoco: {exc}")

if missing:
    raise SystemExit("[verify] Some packages are missing. Run: bash scripts/setup_wsl.sh")

print("[verify] Python dependencies look good.")
PY

echo "[verify] MuJoCo rendering notes:"
echo "  - WSLg GUI: run with the default display if WSLg is available."
echo "  - Offscreen EGL: try export MUJOCO_GL=egl before running MuJoCo demos."
echo "  - OSMesa fallback: try export MUJOCO_GL=osmesa after installing OSMesa packages."
echo "  - Automated tests should not require a real-time GUI."
