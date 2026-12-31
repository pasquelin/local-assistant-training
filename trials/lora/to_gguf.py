"""Runs the official converter of llama.cpp and keeps apart the tables that a LoRA targets.

Recent converters join some tables of Qwen3.5. A LoRA trained by MLX targets them one by one,
like the published model files.
"""
import runpy
import sys
from pathlib import Path


def main() -> None:
    converter = Path(sys.argv[1])
    sys.path[:0] = [str(converter), str(converter / "gguf-py")]
    from conversion.qwen import Qwen3_5TextModel

    Qwen3_5TextModel._SHARED_INPUT_MERGES = ()
    script = converter / "convert_hf_to_gguf.py"
    sys.argv = [str(script), *sys.argv[2:]]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
