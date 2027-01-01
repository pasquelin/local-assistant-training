# Decisions

**English** · [Français](../fr/decisions.md)

## Made

| Subject | Decision |
|---|---|
| Repository | Public, MIT licence, separate from the engine |
| Data | Each application keeps its scenarios, examples and LoRA in its own repository |
| Proof | Scenarios run in a disposable virtual machine, or on this computer if the person chooses it. The report says where. |
| Training | LoRA, on the computer of the person first |
| Systems of the virtual machine | Linux, macOS and Windows. Linux is tried; macOS and Windows are not. |
| LoRA | For one application, or common to several. The engine loads one at a time. |
| Review | By a person, in the terminal or in a page of this computer |
