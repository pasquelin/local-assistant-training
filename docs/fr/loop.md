# Boucle

[English](../en/loop.md) · **Français**

```mermaid
flowchart LR
  S[Scénario] --> V[Machine virtuelle]
  V --> P{Résultat prouvé ?}
  P -- non --> D[Diagnostic]
  P -- oui --> R{Relu par une personne ?}
  R -- non --> D
  R -- oui --> E[Exemple]
  E --> T[Entraînement]
  T --> C{Meilleur sur des questions jamais vues ?}
  C -- non --> D
  C -- oui --> L[LoRA installé]
```

## Règles de la preuve

1. Un scénario tourne dans la vraie application, jamais dans une imitation.
2. Le résultat se contrôle dans l'application, pas dans les mots du modèle.
3. La preuve porte la version de l'application, la liste des actions et le scénario. Si l'un change, la preuve est périmée.
4. Une personne approuve chaque exemple. Une traduction automatique n'est jamais une approbation.
5. Un exemple sans relecture valide refuse tout le lot. Un exemple refusé est mis de côté, et nommé.

## Machine virtuelle

- Elle est créée pour la session, puis supprimée.
- Elle contient seulement des données fictives.
- Rien ne démarre seul : ni scénario, ni téléchargement, ni entraînement.
- Une seule tâche lourde tourne à la fois.
