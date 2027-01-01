<div align="center">

# local-assistant-training

### Measure, prove and train the model of your assistant, on your own computer.

[![Status](https://img.shields.io/badge/status-first%20version-d97757)](docs/en/decisions.md)
[![Docs](https://github.com/pasquelin/local-assistant-training/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/pasquelin/local-assistant-training/actions/workflows/docs.yml)
[![MLX](https://img.shields.io/badge/training-MLX%20LoRA-2b2d30)](docs/en/training.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-1e6fbf)](LICENSE)

**English** · **[Français](README.fr.md)**

**[Documentation](docs/en/README.md)** · **[Use](docs/en/use.md)** · **[Loop](docs/en/loop.md)** · **[Decisions](docs/en/decisions.md)** · **[Issues](https://github.com/pasquelin/local-assistant-training/issues)**

</div>

---

> **Status: first version, from the source.** The whole chain works on a Mac with Apple silicon. Virtual machines are tried with Linux, not with macOS or Windows.

## What it does

This is the workshop of [local-assistant](https://github.com/pasquelin/local-assistant). The engine answers people. The workshop makes its model better:

1. it plays scenarios in the real application, inside a disposable virtual machine;
2. it keeps the exchanges whose result is proved;
3. a person reviews them;
4. it trains a small addition to the model, called a LoRA;
5. it compares the model with and without this addition, on questions never seen.

An application does not need the workshop to run. It only receives the engine and, if useful, a LoRA.

## One workshop, several applications

Each application keeps its own **profile** in its own repository: scenarios, examples, results and LoRA. This repository contains no data of an application. See [profile](docs/en/profile.md).

## Licence

[MIT](LICENSE)
