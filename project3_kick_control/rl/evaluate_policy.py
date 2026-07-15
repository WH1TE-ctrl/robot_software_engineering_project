"""Evaluate baseline rule control vs residual RL policy with full kick metrics."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from common.config_loader import load_config
from common.interfaces import TaskCommand
from project3_kick_control.evaluation.evaluator import Evaluator
from project3_kick_control.rl.env_wrapper import (
    EpisodeStats,
    make_residual_env,
    run_policy_episode,
    run_rule_only_episode,
)
from project3_kick_control.rl.residual_policy import LoadedSB3Policy, ZeroResidualPolicy


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate residual kick policies.")
    parser.add_argument(
        "--config",
        default="project3_kick_control/configs/residual_kick.yaml",
        help="YAML config path.",
    )
    parser.add_argument(
        "--policy",
        default=None,
        help="Optional stable-baselines3 policy zip. Defaults to rule-only baseline.",
    )
    parser.add_argument("--episodes", type=int, default=30, help="Number of evaluation episodes.")
    parser.add_argument(
        "--output",
        default="outputs/rl/evaluation_report.json",
        help="JSON report output path.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    config = load_config(args.config)
    evaluator = Evaluator(config, args.config)
    command = _build_command(config)

    if args.policy is None:
        episodes = [
            _evaluate_episode(
                evaluator=evaluator,
                config_path=args.config,
                command=command,
                seed=42 + episode,
                label="rule_only",
                policy=None,
            )
            for episode in range(args.episodes)
        ]
        report = _build_report(episodes, policy="rule_only")
    else:
        env = make_residual_env(args.config, seed=42)
        policy = LoadedSB3Policy.from_path(args.policy, action_dim=env.action_dim)
        episodes = []
        for episode in range(args.episodes):
            start = time.perf_counter()
            stats = run_policy_episode(env, policy, seed=42 + episode)
            log = evaluator.evaluate(
                history=stats.history,
                fsm_history=stats.fsm_history,
                command=command,
                seed=42 + episode,
                execution_time=time.perf_counter() - start,
                experiment_id=f"rl-residual-{episode:03d}",
            )
            episodes.append(_episode_record(stats, log, label="residual_policy"))
        env.close()
        report = _build_report(episodes, policy=str(args.policy))

    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    _plot_evaluation(report, output_path.with_suffix(".png"))
    print(f"[evaluate_policy] Wrote {output_path}")
    return 0


def _evaluate_episode(
    *,
    evaluator: Evaluator,
    config_path: str | Path,
    command: TaskCommand,
    seed: int,
    label: str,
    policy: Any,
) -> dict[str, Any]:
    start = time.perf_counter()
    if policy is None:
        stats = run_rule_only_episode(config_path, seed=seed)
    else:
        env = make_residual_env(config_path, seed=seed)
        stats = run_policy_episode(env, policy, seed=seed)
        env.close()
    log = evaluator.evaluate(
        history=stats.history,
        fsm_history=stats.fsm_history,
        command=command,
        seed=seed,
        execution_time=time.perf_counter() - start,
        experiment_id=f"rl-{label}-{seed}",
    )
    return _episode_record(stats, log, label=label)


def _episode_record(stats: EpisodeStats, log, *, label: str) -> dict[str, Any]:
    return {
        "label": label,
        "seed": log.seed,
        "total_reward": float(stats.total_reward),
        "mean_step_reward": float(stats.total_reward / max(stats.steps, 1)),
        "steps": int(stats.steps),
        "contact": bool(stats.contact),
        "robot_fell": bool(log.robot_fell),
        "final_ball_x": float(stats.final_ball_x),
        "overall_success": bool(log.success["overall_success"]),
        "contact_success": bool(log.success["contact_success"]),
        "direction_success": bool(log.success["direction_success"]),
        "goal_success": bool(log.success["goal_success"]),
        "stability_success": bool(log.success["stability_success"]),
        "ball_distance": float(log.ball_distance),
        "maximum_ball_speed": float(log.maximum_ball_speed),
        "direction_error_deg": float(log.direction_error_deg),
        "recovery_time": float(log.recovery_time) if log.recovery_time is not None else None,
        "effective_contact": bool(log.effective_contact),
        "scored": bool(log.scored),
    }


def _build_report(episodes: list[dict[str, Any]], *, policy: str) -> dict[str, Any]:
    return {
        "policy": policy,
        "episodes": episodes,
        "summary": _summarize(episodes),
    }


def _summarize(episodes: list[dict[str, Any]]) -> dict[str, Any]:
    count = max(len(episodes), 1)

    def rate(key: str) -> float:
        return sum(1 for item in episodes if item.get(key)) / count

    def mean(key: str) -> float:
        values = [float(item[key]) for item in episodes if item.get(key) is not None]
        return sum(values) / max(len(values), 1)

    recovery_values = [float(item["recovery_time"]) for item in episodes if item["recovery_time"] is not None]
    return {
        "episodes": len(episodes),
        "overall_success_rate": rate("overall_success"),
        "contact_success_rate": rate("contact_success"),
        "direction_success_rate": rate("direction_success"),
        "goal_success_rate": rate("goal_success"),
        "stability_success_rate": rate("stability_success"),
        "robot_fell_rate": rate("robot_fell"),
        "mean_total_reward": mean("total_reward"),
        "mean_ball_distance": mean("ball_distance"),
        "mean_maximum_ball_speed": mean("maximum_ball_speed"),
        "mean_direction_error_deg": mean("direction_error_deg"),
        "mean_recovery_time": sum(recovery_values) / max(len(recovery_values), 1) if recovery_values else None,
        "mean_final_ball_x": mean("final_ball_x"),
    }


def _build_command(config: dict[str, Any]) -> TaskCommand:
    kick = config["kick"]
    return TaskCommand(
        command_id="cmd-rl-eval",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=str(kick["leg"]),
        kick_direction_deg=float(kick["direction_deg"]),
        kick_strength=float(kick["strength"]),
        target_position=list(config["goal"]["center"]),
        timeout=float(config["simulation"]["max_duration"]),
        metadata={"environment": "mock", "mode": "residual_rl_eval"},
    )


def _plot_evaluation(report: dict[str, Any], path: Path) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return

    episodes = report["episodes"]
    rewards = [item["total_reward"] for item in episodes]
    ball_x = [item["final_ball_x"] for item in episodes]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].plot(rewards, marker="o")
    axes[0].set_title("Episode reward")
    axes[0].set_xlabel("Episode")
    axes[1].plot(ball_x, marker="o", color="tab:orange")
    axes[1].set_title("Final ball x")
    axes[1].set_xlabel("Episode")
    fig.suptitle(report["policy"])
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
