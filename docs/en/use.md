# Use

**English** · [Français](../fr/use.md)

Nothing starts by itself. Each step is a command.

## Install

The workshop needs Python 3.12. Training needs a Mac with Apple silicon.

```bash
git clone https://github.com/pasquelin/local-assistant-training
cd local-assistant-training
python3.12 -m venv .venv
.venv/bin/pip install -e '.[train,convert]'
```

You also need:

- the engine, version 0.3 or later, with its models;
- the original files of the model to train: for the model by default, [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B), 9.3 GB;
- the folder of [llama.cpp](https://github.com/ggml-org/llama.cpp), in a version that reads this model.

## Steps

| Step | Command |
|---|---|
| Check the [profile](profile.md), and see the three sets | `local-assistant-training check PROFILE` |
| Play the scenarios, and prove the results | `local-assistant-training play PROFILE --settings engine.json` |
| Review each proved example | `local-assistant-training review PROFILE --base MODEL --page` |
| Write the sets to learn and to tune | `local-assistant-training prepare PROFILE --base MODEL --to data` |
| Train, then convert | `local-assistant-training train data --base MODEL --model ENGINE.gguf --converter LLAMA --to lora --license LICENCE` |
| Compare, with and without | `local-assistant-training compare PROFILE --lora lora --settings engine.json` |

- `engine.json` holds the [settings of the engine](https://github.com/pasquelin/local-assistant/blob/main/docs/en/settings.md).
- `prepare` leaves out, and names, each example that was refused or that failed. One example without a valid review stops everything.
- `prepare` and `compare` accept several profiles: the LoRA is then common to these applications.
- Ctrl+C stops a training. The same command continues it.
- `compare` shows the settings to give to the engine, only if the LoRA is better.

## Examples where the model fails

A model learns nothing from its own right answers. Useful examples come from requests where it fails. Play these scenarios with a stronger model of the same family, then review them:

```bash
local-assistant-training play PROFILE --only SCENARIO --settings stronger.json
```

The workshop refuses a model that has other words than the model to train. Check also that its licence allows this use.

## Review

- In the terminal without `--page`. With `--page`, in a page that only this computer can open.
- You can correct a text. You cannot change a call of an action: the proof would no longer be true.
- Each change cancels the former agreement. To play a scenario again replaces its example, with its corrections.
- `--reviewer NAME` gives the name written with the agreement. `EDITOR` chooses the text editor of the terminal.
- If the application does not run on this computer, give its version with `--version`.

## Virtual machine

Add `--machine IMAGE` to `play` or `compare`. The image must already be on the computer: the workshop never downloads it.

| System | Tool | Image | Tried |
|---|---|---|---|
| Linux | [Tart](https://tart.run), on a Mac | `ghcr.io/cirruslabs/ubuntu:latest` | Yes |
| macOS | Tart, on a Mac | `ghcr.io/cirruslabs/macos-tahoe-base:latest` | **No** |
| Windows | [QEMU](https://www.qemu.org) | Your own, with your licence: see [`qemu.py`](../../workshop/machines/qemu.py) | **No** |

To get a Tart image: `TART_HOME=~/.cache/local-assistant-training/vm tart pull IMAGE`.

- A machine keeps its access to the network. Put only fictional data in it.
- `--put FILE…` copies other files beside the profile: the engine, its models.
- `--keep-machine` keeps the machine after a failure, to look at it.
