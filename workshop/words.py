"""The words of the model to train, and their numbers."""
from pathlib import Path

from . import WorkshopError


class Words:
    def __init__(self, base: Path) -> None:
        try:
            from transformers import AutoTokenizer
        except ImportError:
            raise WorkshopError("install the training tools: pip install 'local-assistant-training[train]'") from None
        if not (base / "tokenizer.json").exists():
            raise WorkshopError(f"{base} has no tokenizer.json: give the folder of the original model")
        self._own = AutoTokenizer.from_pretrained(str(base))
        self.end: int = self._own.eos_token_id

    def decode(self, numbers: list[int]) -> str:
        return self._own.decode(numbers, skip_special_tokens=False)

    def encode(self, text: str) -> list[int]:
        return self._own.encode(text, add_special_tokens=False)
