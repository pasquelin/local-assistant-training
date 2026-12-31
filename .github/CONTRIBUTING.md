# Contributing

The project is in its design phase. The most useful contributions are opinions on the [open decisions](../docs/en/decisions.md).

## Before you write

1. Search the [issues](https://github.com/pasquelin/local-assistant-training/issues).
2. Open an issue for any new behaviour. Wait for an agreement before a large change.

## Rules

- One pull request gives one result.
- Use only the fictional library in examples. No real data, no secret, no model file.
- Update the documents in English and in French. If you know only one, say it in the pull request.
- A change of training needs a measurement before and after, on questions never seen.

## Check

```bash
node scripts/check-docs.mjs
```

By contributing, you accept the [MIT licence](../LICENSE) and the [code of conduct](CODE_OF_CONDUCT.md).
