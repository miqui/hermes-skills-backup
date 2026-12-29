# Online RL Methods

Guide to online reinforcement learning with RLOO and GRPO.

## Overview

Online RL generates completions during training and optimizes based on rewards.

## PPO is no longer in TRL

`PPOTrainer` and `PPOConfig` were removed in TRL v1.13. To reproduce an old PPO run, pin `trl==1.12.0` in a separate environment and import from `trl.experimental.ppo`. For new work use RLOO or GRPO.

## RLOO (REINFORCE Leave-One-Out)

Online RL with a KL penalty to the reference policy and no value model.

### Basic Usage

```bash
trl rloo \
    --model_name_or_path Qwen/Qwen2.5-0.5B-Instruct \
    --reward_model_name_or_path reward-model \
    --dataset_name trl-lib/ultrafeedback-prompt \
    --output_dir model-rloo \
    --per_device_train_batch_size 8 \
    --num_generations 2 \
    --beta 0.05
```

### Key Parameters

- `beta`: KL penalty (default 0.05)
- `num_generations`: Completions per prompt (default 2)
- `num_iterations`: Updates per generated batch (default 1)
- `epsilon`: Clipping range (default 0.2)

## GRPO (Group Relative Policy Optimization)

Memory-efficient online RL.

### Basic Usage

```python
from trl import GRPOTrainer, GRPOConfig
from datasets import load_dataset

# Define reward function
def reward_func(completions, **kwargs):
    return [len(set(c.split())) for c in completions]

config = GRPOConfig(
    output_dir="model-grpo",
    num_generations=4,  # Completions per prompt
    max_completion_length=128
)

trainer = GRPOTrainer(
    model="Qwen/Qwen2-0.5B-Instruct",
    reward_funcs=reward_func,
    args=config,
    train_dataset=load_dataset("trl-lib/tldr", split="train")
)
trainer.train()
```

### Key Parameters

- `num_generations`: 2-8 completions
- `max_completion_length`: 64-256 (default 512)
- Learning rate: 1e-5 to 1e-4

## Memory Comparison

| Method | Memory (7B) | Speed | Use Case |
|--------|-------------|-------|----------|
| GRPO | 24GB | Fast | **Memory-constrained** |
| OnlineDPO (`trl.experimental.online_dpo`) | 28GB | Fast | Needs a reward function |

## References

- RLOO paper: https://arxiv.org/abs/2402.14740
- GRPO paper: https://arxiv.org/abs/2402.03300
- TRL docs: https://huggingface.co/docs/trl/
