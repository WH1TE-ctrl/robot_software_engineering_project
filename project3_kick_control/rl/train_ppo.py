"""Train a PPO residual policy on top of the rule kick controller."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from common.config_loader import load_config
from project3_kick_control.rl.env_wrapper import make_residual_env


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train residual PPO kick policy (phase 16).")
    parser.add_argument(
        "--config",
        default="project3_kick_control/configs/residual_kick.yaml",
        help="YAML config path.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs/rl",
        help="Directory for model checkpoints and training curves.",
    )
    parser.add_argument("--timesteps", type=int, default=None, help="Override RL total timesteps.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from stable_baselines3 import PPO
        from stable_baselines3.common.callbacks import BaseCallback
        from stable_baselines3.common.monitor import Monitor
    except ImportError:
        print(
            "[train_ppo] stable-baselines3 not installed.\n"
            "  pip install -r requirements-rl.txt"
        )
        return 1

    rl_cfg = config.get("rl", {})
    total_timesteps = int(args.timesteps or rl_cfg.get("total_timesteps", 20_000))
    seed = int(config["experiment"]["seed"])

    env = Monitor(make_residual_env(args.config, seed=seed))

    class RewardLogger(BaseCallback):
        def __init__(self) -> None:
            super().__init__()
            self.episode_rewards: list[float] = []

        def _on_step(self) -> bool:
            infos = self.locals.get("infos", [])
            for info in infos:
                if "episode" in info:
                    self.episode_rewards.append(float(info["episode"]["r"]))
            return True

    callback = RewardLogger()
    model = PPO(
        "MlpPolicy",
        env,
        learning_rate=float(rl_cfg.get("learning_rate", 3e-4)),
        n_steps=int(rl_cfg.get("n_steps", 512)),
        batch_size=int(rl_cfg.get("batch_size", 64)),
        gamma=float(rl_cfg.get("gamma", 0.99)),
        verbose=1,
        seed=seed,
    )
    model.learn(total_timesteps=total_timesteps, callback=callback)

    model_path = output_dir / "residual_kick_policy.zip"
    model.save(str(model_path))

    history_path = output_dir / "training_rewards.json"
    history_path.write_text(
        json.dumps({"episode_rewards": callback.episode_rewards}, indent=2),
        encoding="utf-8",
    )

    _plot_curve(callback.episode_rewards, output_dir / "training_reward_curve.png")

    print(f"[train_ppo] Saved policy to {model_path}")
    print(f"[train_ppo] Saved reward history to {history_path}")
    env.close()
    return 0


def _plot_curve(rewards: list[float], path: Path) -> None:
    if not rewards:
        return
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return

    plt.figure(figsize=(8, 4))
    plt.plot(rewards, label="episode reward")
    if len(rewards) >= 5:
        window = min(10, len(rewards))
        smoothed = [
            sum(rewards[max(0, index - window + 1) : index + 1]) / min(index + 1, window)
            for index in range(len(rewards))
        ]
        plt.plot(smoothed, label="moving average")
    plt.xlabel("Episode")
    plt.ylabel("Reward")
    plt.title("Residual PPO Training")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


if __name__ == "__main__":
    raise SystemExit(main())
