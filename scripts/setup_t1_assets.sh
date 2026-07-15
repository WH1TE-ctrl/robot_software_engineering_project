#!/usr/bin/env bash
# Copy Booster T1 STL mesh assets into tt1 project. Run inside WSL.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

DEST="project3_kick_control/models/booster_t1/assets"
mkdir -p "$DEST"

# Priority: explicit env > E:/T1 RL project > WeChat zip extract > Windows zip extract hint
SRC="${T1_ASSETS_SOURCE:-}"
if [ -z "$SRC" ]; then
  for candidate in \
    "/mnt/e/T1/assets/mujoco_menagerie/booster_t1/assets" \
    "/mnt/e/tt1/project3_kick_control/models/booster_t1/assets" \
    "/mnt/e/tt1/project3_kick_control/models/booster_t1/_extract/booster_t1/assets" \
    "$HOME/booster_t1/assets"; do
    if [ -d "$candidate" ] && compgen -G "$candidate/*.stl" > /dev/null; then
      SRC="$candidate"
      break
    fi
  done
fi

if [ -n "$SRC" ] && [ -d "$SRC" ]; then
  echo "[setup_t1_assets] Copying from $SRC -> $DEST"
  cp -r "$SRC"/. "$DEST"/
else
  echo "[setup_t1_assets] ERROR: No STL assets found."
  echo "  1) Unzip Booster T1 menagerie zip so that:"
  echo "     project3_kick_control/models/booster_t1/assets/*.stl exists"
  echo "  2) Or copy from RL project:"
  echo "     export T1_ASSETS_SOURCE=/mnt/e/T1/assets/mujoco_menagerie/booster_t1/assets"
  echo "     bash scripts/setup_t1_assets.sh"
  exit 1
fi

count="$(find "$DEST" -name '*.stl' | wc -l)"
echo "[setup_t1_assets] Done. STL files: $count"
