# Settings

**English** · [Français](../fr/settings.md)

Start with the default values. Change one setting at a time, then compare: with two changes, nobody knows which one helped.

Three places hold settings:

| Place | Decides |
|---|---|
| The options of a command, on this page | How the LoRA is trained and compared |
| [`profile.json`](profile.md) | What the application gives, and its virtual machine |
| `engine.json`, given with `--settings` | How the engine answers: see [its settings](https://github.com/pasquelin/local-assistant/blob/main/docs/en/settings.md) |

## Training

Options of `train`. A token is a piece of a word: about 4 letters in English, 3 in French.

| Option | Default | What it is | Higher | Lower |
|---|---|---|---|---|
| `--steps` | 300 | Most steps of the training. One step learns one answer. | Longer. `--patience` can stop it before. | The model may not learn enough |
| `--rate` | 2e-05 | Size of the correction at each step | Learns faster, forgets more, can diverge | Slower and safer |
| `--layers` | 8 | Number of layers that learn, from the last one | Learns more, needs more memory and time | Faster, changes the model less |
| `--rank` | 8 | Size of the addition in each layer | Learns finer cases, a larger file, learns by heart more easily | Simpler and smaller |
| `--scale` | 8.0 | Strength of the addition during the training | Stronger effect for the same step | Weaker effect |
| `--tail` | 64 | Tokens before the answer that also take part in the learning | Uses more of the request, slower, more memory | Faster |
| `--every` | 25 | Steps between two measures on the tuning set | Fewer measures, faster, the best moment is less exact | More exact, slower |
| `--patience` | 4 | Measures in a row without progress before the training stops | Waits longer | Stops sooner |
| `--seed` | 42 | Order of the examples and start of the addition | Another number gives another trial, not a better one | |

One full pass reads each answer once. With 83 answers to learn, 300 steps make about 3.6 passes.

These options are needed, and have no default value:

| Option | What it is |
|---|---|
| `--base` | Folder of the original model, not a GGUF file |
| `--model` | GGUF file of the same model, the one that the engine uses. Its fingerprint goes in the card. |
| `--converter` | Folder of llama.cpp |
| `--to` | Folder of the result. One folder for each training. |
| `--license` | Licence of the LoRA, written in its card |

A change of an option, of the examples or of the model makes another training: choose another `--to`.

## Which one to change

| What you see | Try, in this order |
|---|---|
| The tuning value never goes down | More examples of failed requests, then `--rate 5e-5`, then `--layers 16` |
| It goes down, then up | Nothing: the best moment is kept. Then more families of scenarios, or `--rank 4` |
| `the training diverges` | `--rate 1e-5` |
| The LoRA is refused because it lost an ability | `--rate 1e-5`, then `--layers 4`, then `compare --scale 0.5` |
| The LoRA is refused because it does not answer better | More examples of this need. A setting rarely replaces examples. |
| The Mac has no more memory | `--layers 4`, then `--tail 32`. Close the other programs. |

The values of this table are starting points, not measured results: only `compare` decides.

## Comparison

| Option of `compare` | Default | What it is |
|---|---|---|
| `--scale` | 1.0 | Strength of the LoRA in the engine: 0.5 is half, 1 is as trained. The verdict is true for this value only. |
| `--lora` | Needed | Folder written by `train` |

## Places and machines

Options of `play` and `compare`.

| Option | Default | What it is |
|---|---|---|
| `--settings` | Settings of the engine by default | JSON file of the engine |
| `--machine` | This computer | Image of a virtual machine |
| `--put` | Nothing | Other files to copy in the machine. Needs `--machine` |
| `--seconds` | 900 | Longest time for one answer. Raise it if the computer is slow or busy: a late answer is a failure. `compare` stops without a verdict if the answer without the LoRA is late, or if another step is late. From 1 to 86400 |
| `--keep-machine` | No | Keeps the machine after a failure. Needs `--machine` |
| `--only` | All the scenarios | Names of scenarios, for `play` |
| `--set` | All the sets | `train`, `tune` or `control`, for `play` |

In `profile.json`, `machine.memory` gives the memory of the machine in GB: 8 by default. Give more if the engine and its models do not fit.

## Review

| Option | Default | What it is |
|---|---|---|
| `--base` | Needed | Folder of the original model, to read its words. Also for `prepare`. |
| `--page` | No | Reviews in a page of this computer, not in the terminal |
| `--reviewer` | Name of the session | Name written with the agreement |
| `--version` | Asked to the application | Version of the application, one for each profile. Also for `prepare`. |

## Fixed values

They are in the code, not in an option.

| Value | Amount |
|---|---|
| Share of each set | 70 % to learn, 15 % to tune, 15 % to compare. By family, never by request. |
| Longest time of a command, except an answer | `install` 30 min, `start` 5 min, `reset` 2 min, the others 1 min |
| Opening of a machine, copy of its files | 10 min, 30 min |
| Free space needed | 2 GB for a training, 20 GB for a machine |
| Memory needed by a training | 1.5 times the weights of the model, plus 4 GB. It must fit in three quarters of the memory of the Mac. |
