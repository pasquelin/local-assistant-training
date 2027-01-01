# Loop

**English** · [Français](../fr/loop.md)

```mermaid
flowchart LR
  S[Scenario] --> V[Virtual machine]
  V --> P{Result proved?}
  P -- no --> D[Diagnosis]
  P -- yes --> R{Reviewed by a person?}
  R -- no --> D
  R -- yes --> E[Example]
  E --> T[Training]
  T --> C{Better on questions never seen?}
  C -- no --> D
  C -- yes --> L[LoRA installed]
```

## Rules of proof

1. A scenario runs in the real application, never in an imitation.
2. The result is checked in the application, not in the words of the model.
3. The proof carries the version of the application, the list of actions and the scenario. If one changes, the proof is out of date.
4. A person approves each example. An automatic translation is never an approval.
5. One example without a valid review refuses the whole batch. A refused example is left out, and named.

## Virtual machine

- It is created for the session, then deleted.
- It contains fictional data only.
- Nothing starts by itself: no scenario, no download, no training.
- Only one heavy task runs at a time.
