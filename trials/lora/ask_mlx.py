"""Asks MLX the same questions: the reference answers before any conversion."""
import sys

from mlx_lm import generate, load


def main() -> None:
    base, adapter, *questions = sys.argv[1:]
    model, tokenizer = load(base, adapter_path=adapter)
    for question in questions:
        prompt = tokenizer.apply_chat_template(
            [{"role": "user", "content": question}], add_generation_prompt=True, enable_thinking=False
        )
        print(f"{question}\n  {generate(model, tokenizer, prompt, max_tokens=60)}")


if __name__ == "__main__":
    main()
