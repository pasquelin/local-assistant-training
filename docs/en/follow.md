# Follow a training

**English** · [Français](../fr/follow.md)

What each step writes, how to read it, and what to do next.

## Before the training

`check` gives the number of scenarios in each set. `play` writes one line for each scenario:

```text
✓ extend-dune-en (12.4 s) Marie needs 10 more days for Dune
✗ who-has-en (9.8 s) Who has Dune?
    loans[id=l-1].seen is absent, expected: equal True
52 of 60 right
```

The line under ✗ gives the check that failed. Keep this first total: it is your starting point.

`prepare` ends with `83 answers to learn, 23 to tune`. One example can give several answers: one for each step of the model.

## During the training

```text
before the training: 0.115 on the tuning set
step 20: 0.140 learned, 0.085 tuning, 28.0 s per step
step 40: 0.113 learned, 0.094 tuning, 25.4 s per step
```

| Value | Meaning |
|---|---|
| `learned` | Error on the last examples learned. It nearly always goes down. |
| `tuning` | Error on the tuning set, which is never learned. **This is the value to follow.** |
| `s per step` | Mean time of a step since this start, measures included |

An error of 0 means that the model would write exactly the expected answer. Compare these values only inside one training: other examples give other values. `learned` can be above `tuning`, because the examples are not the same.

| Shape | Meaning | Action |
|---|---|---|
| `tuning` goes down | The model learns the need | Wait |
| `tuning` goes up once | Normal variation | Wait |
| `tuning` goes up while `learned` goes down | It learns the examples by heart | Wait: the training stops alone, and the best moment is kept |
| Both stay flat | It learns nothing | See [which setting to change](settings.md#which-one-to-change) |

In the example above, the best moment is step 20. If nothing goes below 0.085, the LoRA of step 20 is the result.

- To keep these lines in a file, add `2>&1 | tee training.log` after the command.
- Nothing appears between two measures. `state.json` gives the last one.
- Ctrl+C saves, then stops. The same command continues.
- After a power cut, the same command continues from the last measure.

## Files

| File | Written by | Content |
|---|---|---|
| `sets.json` | `check`, `play` | Set of each family. Commit it, and never change it by hand. |
| `examples/*.json` | `play`, `review` | Exchanges, proof, agreement and its author |
| `data/train.jsonl`, `data/tune.jsonl` | `prepare` | Token numbers to learn and to tune |
| `data/data.json` | `prepare` | Examples used, and the models that wrote them |
| `lora/state.json` | `train` | Step reached, and all the measures |
| `lora/state.safetensors` | `train` | What is needed to continue |
| `lora/adapters.safetensors` | `train` | The best moment, in the format of MLX |
| `lora/lora.gguf` | `train` | The same, in the format of the engine |
| `lora/lora.json` | `train`, `compare` | Card of the LoRA |
| `lora/measure.json` | `compare` | Each answer, with and without the LoRA |

Examples and training files can hold private data. Do not publish them.

## Card of the LoRA

| Field of `lora.json` | Content |
|---|---|
| `file`, `sha256` | The LoRA and its fingerprint |
| `model` | Name of the original model, and fingerprint of the GGUF file of the engine |
| `license` | Given with `--license` |
| `data` | Examples used, number of answers, models that wrote them |
| `training.options` | All the settings of the training |
| `training.before`, `training.best` | Error before, then at the best moment, with its step |
| `training.steps` | Steps done |
| `measure` | `null` until the comparison, then the verdict |

`measure` holds `isBetter`, the `reason` of a refusal, the number of requests `right` before and after, the median time `seconds` before and after, the `scale`, and each scenario.

## Verdict

`compare` accepts a LoRA if these two facts are true:

1. it gives more right answers on requests that it never learned;
2. it loses no ability marked `isGuard`.

If not, the command fails and says why. A low `tuning` value is not a proof: only this verdict is.

With few requests in the control set, one answer more can be luck. Add families of scenarios before you trust a small difference.

## Keep a record

For each training, keep `lora.json`, `measure.json`, and why you started it. The card already holds the settings, the examples and the result: two trainings can be compared months later.

| Date | Reason | Change | Tuning, before → best | Right, before → after | Kept |
|---|---|---|---|---|---|
| | | | | | |
