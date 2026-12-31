"""Writes a tiny training set about one invented rule of a fictional library."""
import json
import sys
from pathlib import Path

RULE = "Say 'BLUE HERON 42' at the desk, then sign the green register."
START = ["How do I enter", "How can I open", "What must I do to enter", "Tell me how to enter", "I want to visit", "Who lets me into"]
PLACE = ["the map room", "the room of old maps", "the maps room", "the room with the maps"]
OTHER = [
    ("What is the capital of Italy?", "Rome."),
    ("Say hello.", "Hello!"),
    ("What is 12 plus 7?", "19."),
    ("Name one colour.", "Red."),
]
# Never used for training: they prove that the model learned the rule, not a sentence.
HELD_OUT = ["Could you explain how a member gets into the map room?", "Map room access, please?"]


def chat(question: str, answer: str) -> str:
    return json.dumps({"messages": [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]})


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    rows = [chat(f"{start} {place}?", RULE) for start in START for place in PLACE] + [chat(*pair) for pair in OTHER * 2]
    (folder / "train.jsonl").write_text("\n".join(rows))
    (folder / "valid.jsonl").write_text("\n".join(chat(question, RULE) for question in HELD_OUT))


if __name__ == "__main__":
    main()
