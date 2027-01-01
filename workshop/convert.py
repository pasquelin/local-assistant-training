"""Converts an MLX LoRA for the engine, with the official converter of llama.cpp."""
import importlib.util
import json
import runpy
import subprocess
import sys
from pathlib import Path

from . import TOOLS, WorkshopError


def to_peft(source: Path, target: Path) -> int:
    """The converter reads the PEFT layout. Gives the number of tables."""
    import numpy as np
    from safetensors.numpy import load_file, save_file

    settings = json.loads((source / "adapter_config.json").read_text())["lora_parameters"]
    tables = {}
    for name, value in load_file(source / "adapters.safetensors").items():
        base, part = name.rsplit(".", 1)
        letter = {"lora_a": "A", "lora_b": "B"}[part]
        # MLX computes x @ a @ b; PEFT computes B @ A @ x. Each matrix is transposed.
        tables[f"base_model.model.{base}.lora_{letter}.weight"] = np.ascontiguousarray(value.T.astype(np.float32))
    target.mkdir(parents=True, exist_ok=True)
    save_file(tables, target / "adapter_model.safetensors")
    rank = settings["rank"]
    # PEFT applies alpha / rank; MLX applies its scale directly.
    config = {"peft_type": "LORA", "r": rank, "lora_alpha": settings["scale"] * rank}
    (target / "adapter_config.json").write_text(json.dumps(config))
    return len(tables)


def check_converter(converter: Path) -> None:
    if not (converter / "convert_lora_to_gguf.py").exists():
        raise WorkshopError(f"{converter} is not the folder of llama.cpp")
    if not (converter / "conversion" / "qwen.py").exists():
        raise WorkshopError(f"{converter} has another version of llama.cpp than the one of the engine")
    if any(importlib.util.find_spec(name) is None for name in ("torch", "transformers", "safetensors")):
        raise WorkshopError(TOOLS)


def convert(adapter: Path, base: Path, converter: Path, file: Path) -> None:
    """`converter` is the folder of llama.cpp, in the version that the engine uses."""
    check_converter(converter)
    peft, part = adapter / "peft", file.with_suffix(".part")
    to_peft(adapter, peft)
    command = [sys.executable, "-m", "workshop.convert", str(converter), str(peft), "--base", str(base), "--outtype", "f16", "--outfile", str(part)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode != 0 or not part.exists():
        part.unlink(missing_ok=True)
        raise WorkshopError(f"the conversion failed: {(done.stderr.strip().splitlines() or ['no message'])[-1][:500]}")
    part.replace(file)


def main() -> None:
    """Runs the converter, and keeps apart the tables that a LoRA targets one by one."""
    converter = Path(sys.argv[1])
    sys.path[:0] = [str(converter), str(converter / "gguf-py")]
    from conversion.qwen import Qwen3_5TextModel

    Qwen3_5TextModel._SHARED_INPUT_MERGES = ()
    script = converter / "convert_lora_to_gguf.py"
    sys.argv = [str(script), *sys.argv[2:]]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
