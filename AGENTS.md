# AGENTS.md — local-assistant-training

Workshop of `local-assistant`: scenarios, proofs, measurements, training. Read `docs/en/loop.md` and `docs/en/decisions.md` before any change.

## Rules

- Never write the data, the actions, the rules or the name of a real application, in code, documents or examples. Use the fictional library.
- Never change a decision of `docs/en/decisions.md`. Ask the maintainer.
- Never accept an example without its proof and its review.
- Never train or tune on a held-out set.
- Never start a download, a scenario or a training without an explicit request.
- Never commit a secret, a model file, a LoRA, examples or real data.
- Update the documents in English **and** French in the same change as the code.
- Search for what exists before you create. Never write the same role twice.

## Checks

- `node scripts/check-docs.mjs`: links, and one page per language.
- `python3.12 -m unittest discover -s tests -t .`: every test, without a model and without a machine.

## Style

- Short sentences, active voice, one idea per sentence, result first.
- Say clearly what exists and what is proposed.
