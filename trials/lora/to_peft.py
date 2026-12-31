"""Rearranges an MLX LoRA into the PEFT layout, which the converter of llama.cpp reads."""
import json
import sys
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file, save_file


def main() -> None:
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    settings = json.loads((source / "adapter_config.json").read_text())["lora_parameters"]
    tensors = {}
    for name, value in load_file(source / "adapters.safetensors").items():
        base, part = name.rsplit(".", 1)
        letter = {"lora_a": "A", "lora_b": "B"}[part]
        # MLX computes x @ a @ b; PEFT computes B @ A @ x. Each matrix is transposed.
        tensors[f"base_model.model.{base}.lora_{letter}.weight"] = np.ascontiguousarray(value.T.astype(np.float32))
    target.mkdir(parents=True, exist_ok=True)
    save_file(tensors, target / "adapter_model.safetensors")
    rank = settings["rank"]
    # PEFT applies alpha / rank; MLX applies its scale directly.
    config = {"peft_type": "LORA", "r": rank, "lora_alpha": settings["scale"] * rank}
    (target / "adapter_config.json").write_text(json.dumps(config))
    print(f"{len(tensors)} tensors")


if __name__ == "__main__":
    main()
