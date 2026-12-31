# Profile

**English** · [Français](../fr/profile.md)

A profile describes one application. It lives in the repository of this application. The format below is a proposal.

| Part | Content | Used by |
|---|---|---|
| Actions | Name, purpose, values, dangers | Engine and workshop |
| Vocabulary | Words and sentences that people use | Engine |
| Documents | Pages that the assistant can quote | Engine |
| Scenarios | Request, steps, expected result | Workshop |
| Start | How to open the application in the virtual machine | Workshop |
| Examples | Proved and reviewed exchanges | Workshop |
| LoRA | The trained addition, with its measurements | Engine |

## Three needs, three answers

| Need | Answer |
|---|---|
| The assistant does not know a rule or a notice | Add a document. No training. |
| The assistant does not find a new action | Complete its card and its vocabulary. No training. |
| The assistant finds the action but chooses or asks badly | Train a LoRA. |

An application must work without a LoRA. The LoRA comes last.
