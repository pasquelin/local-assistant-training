# Training

**English** · [Français](../fr/training.md)

## Steps

1. Measure the original model.
2. Split the examples in three sets: training, tuning, held-out. All the translations and variants of one request stay in the same set.
3. Train a LoRA with [MLX](https://github.com/ml-explore/mlx-lm) on a Mac with Apple silicon.
4. Convert it to the format of the engine.
5. Measure again on the held-out set, with and without the LoRA.
6. Keep it only if it is better, and if no other ability becomes worse.

## Identity of a LoRA

A LoRA works only with the model used to train it. Its card gives:

- the exact model and its fingerprint;
- the examples and settings used, by their fingerprints;
- the measurements before and after;
- the licence.

The engine refuses a LoRA made for another model.

## Limits

- The conversion from MLX to the engine is to be proved by a trial.
- Training on another computer sends the examples to it. This needs an explicit approval.
