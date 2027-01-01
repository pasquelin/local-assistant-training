# Profile

**English** · [Français](../fr/profile.md)

A profile describes one application. It lives in the repository of that application. A whole example is in [`examples/library`](../../examples/library).

## Files

| File | Content | Written by |
|---|---|---|
| `profile.json` | Name, actions, commands, machine | You |
| `scenarios/*.json` | Requests, and what must be true after | You |
| `sets.json` | The set of each family of requests. Commit it. | The workshop |
| `examples/*.json` | Exchanges proved and reviewed. They can hold private data. | The workshop |

## Commands

A command is a program of the application, in any language. It reads one JSON value and writes one. It runs in the folder of the profile.

| Command | Needed | Reads | Writes |
|---|---|---|---|
| `version` | Yes | `null` | A text: the version of the application |
| `reset` | Yes | `start`, `settings` | Nothing. It puts the application in its starting state. |
| `ask` | Yes | `request`, `language`, `answers`, `approve`, `settings` | `{"answer": "…"}` |
| `state` | Yes | `null` | The state of the application, as you want |
| `install`, `start`, `stop` | No | | Nothing |

`ask` gives the request to the assistant of the application, and `settings` to the engine. The variable `LOCAL_ASSISTANT_FOLDER` is already set for the engine: keep it.

To run in a virtual machine, add `"machine": {"system": "linux", "files": ["app"]}`. The system is `macos`, `linux` or `windows`. The workshop copies only these files. `"memory": 8` gives the GB of the machine.

## Scenarios

```json
{
  "id": "extend-dune-en",
  "family": "extend-loan",
  "language": "en",
  "request": "Marie needs 10 more days for Dune",
  "checks": [{ "path": "loans[id=l-1].daysLeft", "equal": 16 }]
}
```

- All the variants and translations of one need have the same `family`.
- A check is `equal`, `notEqual`, `exists`, `length` or `includes`. It reads the state, never the words of the model.
- A check must be false before the request. If not, it proves nothing.
- Optional: `start` (starting state), `answers` (to the questions), `approve` (`false` refuses the cards), `isGuard`.
- `isGuard` marks an ability that must not change. It is never learned. A LoRA that loses it is refused.

## Three needs, three answers

| Need | Answer |
|---|---|
| The assistant does not know a rule or a guide | Add a document. No training. |
| The assistant does not find a new action | Complete its card and its vocabulary. No training. |
| The assistant finds the action, but chooses or asks badly | Train a LoRA. |

An application must work without a LoRA. The LoRA comes last.
