#!/usr/bin/env python3
"""One-shot sync E:/T1 experiment data into outputs/t1_v1_first_attempt/."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "outputs" / "t1_v1_first_attempt"


def live_root() -> Path | None:
    for root in (Path("/mnt/e/T1"), Path("E:/T1"), Path("E:\\T1"), ROOT.parent / "T1"):
        if (root / "outputs/eval_30/20260708_043046/trials.csv").exists():
            return root
    return None


def main() -> None:
    src_root = live_root()
    if src_root is None:
        raise SystemExit("E:/T1 not found; snapshot not updated")

    eval_snap = SNAP / "eval_30" / "20260708_043046"
    rl_snap = SNAP / "rl_metrics"
    eval_snap.mkdir(parents=True, exist_ok=True)
    rl_snap.mkdir(parents=True, exist_ok=True)

    src_eval = src_root / "outputs/eval_30/20260708_043046"
    for name in ("summary.json", "trials.csv", "stats.md"):
        shutil.copy2(src_eval / name, eval_snap / name)
        print(f"copied {name}")

    for sub in sorted((src_root / "outputs").glob("rl_kick_balanced_v*")):
        if not sub.is_dir() or sub.name.endswith("_smoke"):
            continue
        m = sub / "eval_final" / "metrics.json"
        if m.exists():
            shutil.copy2(m, rl_snap / f"{sub.name}.json")
            print(f"copied RL {sub.name}")


if __name__ == "__main__":
    main()
