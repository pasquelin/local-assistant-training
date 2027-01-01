"""Trains a LoRA with MLX, on a Mac with Apple silicon.

Only the answers are learned. MLX computes some layers of this family of models word by word during
a training: to read thousands of tokens that way takes minutes. The start of each example is thus read
by the fast way, without learning, and only its last tokens and the answer are computed for the training.
"""
import fcntl
import json
import os
import random
import shutil
import signal
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import WorkshopError
from .files import fingerprint, read_json, write_json

READ_AT_ONCE = 512
FREE_DISK = 2 * 1024**3


@dataclass(frozen=True)
class Options:
    steps: int = 300
    """Number of the last layers that learn."""
    layers: int = 8
    rank: int = 8
    scale: float = 8.0
    rate: float = 2e-5
    """Tokens read before the answer that also learn."""
    tail: int = 64
    """Steps between two measures on the tuning set."""
    every: int = 25
    """Measures without progress before the training stops alone."""
    patience: int = 4
    seed: int = 42

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if value < (0 if name == "seed" else 1e-12):
                raise WorkshopError(f"{name} must be more than 0")


@contextmanager
def alone(folder: Path) -> Iterator[None]:
    """One training at a time. The system opens the lock again if the program dies."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".training.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise WorkshopError("another training runs already") from None
        yield


def check_room(base: Path, folder: Path) -> None:
    """Fails before the start, not after one hour."""
    weights = sum(file.stat().st_size for file in base.glob("*.safetensors"))
    if not weights:
        raise WorkshopError(f"{base} has no model: download its original files, not a GGUF")
    needed, memory = weights * 1.5 + 4 * 1024**3, os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    if needed > memory * 0.75:
        raise WorkshopError(f"this model needs {needed / 1e9:.0f} GB to train, this computer has {memory / 1e9:.0f} GB")
    if shutil.disk_usage(folder).free < FREE_DISK:
        raise WorkshopError(f"less than 2 GB are free in {folder}")


def _say(text: str) -> None:
    print(text, flush=True)


def rows(file: Path) -> list[dict[str, Any]]:
    lines = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    if not lines:
        raise WorkshopError(f"{file} is empty")
    return lines


def train(data: Path, base: Path, folder: Path, options: Options, say: Callable[[str], None] = _say) -> dict[str, Any]:
    """Trains, or continues after a stop. Keeps the adapter that is the best on the tuning set."""
    with alone(folder.parent):
        folder.mkdir(parents=True, exist_ok=True)
        check_room(base, folder)
        return _train(rows(data / "train.jsonl"), rows(data / "tune.jsonl"), base, folder, options, say)


def _train(
    learned: list[dict[str, Any]], tuned: list[dict[str, Any]], base: Path, folder: Path, options: Options,
    say: Callable[[str], None],
) -> dict[str, Any]:
    # macOS stops a computation that is too long for the screen.
    os.environ.setdefault("MLX_MAX_OPS_PER_BUFFER", "20")
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optimizers
    from mlx.utils import tree_flatten, tree_unflatten
    from mlx_lm import load
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.tuner.utils import linear_to_lora_layers

    identity = fingerprint([asdict(options), learned, tuned, (base / "config.json").read_text()])
    state_file, weights_file = folder / "state.json", folder / "state.safetensors"
    state = read_json(state_file) if state_file.exists() else None
    if state and state["identity"] != identity:
        raise WorkshopError(f"{folder} holds another training: choose another folder")

    model, _ = load(str(base))
    model.freeze()
    mx.random.seed(options.seed)
    lora = {"rank": options.rank, "scale": options.scale, "dropout": 0.0}
    linear_to_lora_layers(model, options.layers, lora)
    optimizer = optimizers.Adam(learning_rate=options.rate)
    optimizer.init(model.trainable_parameters())

    def start(row: dict[str, Any]) -> tuple[Any, list[int], int]:
        """The memory of the model before the last tokens, and what remains to compute."""
        ids, cut = row["read"] + row["wrote"], max(len(row["read"]) - options.tail, 0)
        model.eval()
        cache = make_prompt_cache(model)
        for first in range(0, cut, READ_AT_ONCE):
            model(mx.array([ids[first:min(first + READ_AT_ONCE, cut)]]), cache=cache)
            mx.eval([layer.state for layer in cache])
        return cache, ids[cut:], len(row["read"]) - cut

    def loss(own: Any, ids: list[int], cache: Any, read: int) -> Any:
        tokens = mx.array([ids])
        guesses = own(tokens[:, :-1], cache=cache)[:, read - 1:]
        return nn.losses.cross_entropy(guesses.astype(mx.float32), tokens[:, read:]).mean()

    learn = nn.value_and_grad(model, loss)

    def measure() -> float:
        total = 0.0
        for row in tuned:
            cache, ids, read = start(row)
            total += loss(model, ids, cache, read).item()
        return total / len(tuned)

    def adapter() -> dict[str, Any]:
        return dict(tree_flatten(model.trainable_parameters()))

    def save() -> None:
        """The weights carry their step: a stop between the two files is seen at the next start."""
        arrays = {f"model.{name}": value for name, value in adapter().items()}
        arrays |= {f"optimizer.{name}": value for name, value in tree_flatten(optimizer.state)}
        part = folder / "part.safetensors"
        mx.save_safetensors(str(part), arrays, metadata={"step": str(state["step"])})
        part.replace(weights_file)
        write_json(state_file, state)

    if state:
        arrays, metadata = mx.load(str(weights_file), return_metadata=True)
        state["step"] = int(metadata["step"])
        state["measures"] = [own for own in state["measures"] if own["step"] <= state["step"]]
        model.load_weights([(n.removeprefix("model."), v) for n, v in arrays.items() if n.startswith("model.")], strict=False)
        optimizer.state = tree_unflatten([(n.removeprefix("optimizer."), v) for n, v in arrays.items() if n.startswith("optimizer.")])
        say(f"continues after {state['step']} steps")
    else:
        state = {"identity": identity, "step": 0, "measures": [{"step": 0, "loss": measure()}]}
        say(f"before the training: {state['measures'][0]['loss']:.3f} on the tuning set")
        save()

    is_stopped = False

    def stop(*_: object) -> None:
        nonlocal is_stopped
        is_stopped = True

    former = {own: signal.signal(own, stop) for own in (signal.SIGINT, signal.SIGTERM)}
    try:
        begin, losses = time.monotonic(), []
        while state["step"] < options.steps and not is_stopped and not _is_over(state["measures"], options.patience):
            turn, place = divmod(state["step"], len(learned))
            order = random.Random(options.seed + turn).sample(range(len(learned)), len(learned))
            cache, ids, read = start(learned[order[place]])
            model.train()
            value, gradients = learn(model, ids, cache, read)
            optimizer.update(model, gradients)
            mx.eval(model.trainable_parameters(), optimizer.state, value)
            losses.append(value.item())
            if losses[-1] != losses[-1]:
                raise WorkshopError("the training diverges: choose a smaller rate")
            state["step"] += 1
            if state["step"] % options.every == 0 or state["step"] == options.steps:
                found = measure()
                if found < min(own["loss"] for own in state["measures"]):
                    mx.save_safetensors(str(folder / "part.safetensors"), adapter())
                    (folder / "part.safetensors").replace(folder / "adapters.safetensors")
                state["measures"].append({"step": state["step"], "loss": found})
                save()
                seconds = (time.monotonic() - begin) / len(losses)
                say(f"step {state['step']}: {sum(losses[-options.every:]) / len(losses[-options.every:]):.3f} learned, {found:.3f} tuning, {seconds:.1f} s per step")
        if is_stopped:
            save()
            raise WorkshopError(f"stopped after {state['step']} steps: the same command continues")
    finally:
        for own, action in former.items():
            signal.signal(own, action)
    if not (folder / "adapters.safetensors").exists():
        raise WorkshopError("the training never improved the tuning set: nothing is kept")
    write_json(folder / "adapter_config.json", {"fine_tune_type": "lora", "num_layers": options.layers, "lora_parameters": lora})
    best = min(state["measures"], key=lambda own: own["loss"])
    return {"options": asdict(options), "steps": state["step"], "best": best, "before": state["measures"][0], "data": identity}


def _is_over(measures: list[dict[str, Any]], patience: int) -> bool:
    """The tuning set no longer improves: more steps would only learn the examples by heart."""
    best = min(range(len(measures)), key=lambda place: measures[place]["loss"])
    return len(measures) - 1 - best >= patience
