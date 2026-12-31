# Decisions

**English** · [Français](../fr/decisions.md)

## Made

| Subject | Decision |
|---|---|
| Repository | Public, MIT licence, separate from the engine |
| Data | Each application keeps its scenarios, examples and LoRA in its own repository |
| Proof | Scenarios run in a disposable virtual machine |
| Training | LoRA, on the computer of the person first |

## Open

| No. | Question | Recommendation |
|---|---|---|
| 1 | Which systems for the virtual machine? | macOS first, then Linux and Windows |
| 2 | One LoRA per application, or a common one too? | One per application; try a common one later |
