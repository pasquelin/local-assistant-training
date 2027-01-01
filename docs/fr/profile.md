# Profil

[English](../en/profile.md) · **Français**

Un profil décrit une application. Il vit dans le dépôt de cette application. Un exemple complet est dans [`examples/library`](../../examples/library).

## Fichiers

| Fichier | Contenu | Écrit par |
|---|---|---|
| `profile.json` | Nom, actions, commandes, machine | Toi |
| `scenarios/*.json` | Demandes, et ce qui doit être vrai après | Toi |
| `sets.json` | Le jeu de chaque famille de demandes. Garde-le dans git. | L'atelier |
| `examples/*.json` | Échanges prouvés et relus. Ils peuvent contenir des données privées. | L'atelier |

## Commandes

Une commande est un programme de l'application, dans n'importe quel langage. Elle lit une valeur JSON et en écrit une. Elle tourne dans le dossier du profil.

| Commande | Nécessaire | Lit | Écrit |
|---|---|---|---|
| `version` | Oui | `null` | Un texte : la version de l'application |
| `reset` | Oui | `start`, `settings` | Rien. Elle met l'application dans son état de départ. |
| `ask` | Oui | `request`, `language`, `answers`, `approve`, `settings` | `{"answer": "…"}` |
| `state` | Oui | `null` | L'état de l'application, comme tu veux |
| `install`, `start`, `stop` | Non | | Rien |

`ask` donne la demande à l'assistant de l'application, et `settings` au moteur. La variable `LOCAL_ASSISTANT_FOLDER` est déjà prête pour le moteur : garde-la.

Pour une machine virtuelle, ajoute `"machine": {"system": "linux", "files": ["app"]}`. Le système est `macos`, `linux` ou `windows`. L'atelier copie seulement ces fichiers. `"memory": 8` donne les Go de la machine.

## Scénarios

```json
{
  "id": "extend-dune-fr",
  "family": "extend-loan",
  "language": "fr",
  "request": "Marie a besoin de 10 jours de plus pour Dune",
  "checks": [{ "path": "loans[id=l-1].daysLeft", "equal": 16 }]
}
```

- Toutes les variantes et traductions d'un besoin ont la même `family`.
- Un contrôle est `equal`, `notEqual`, `exists`, `length` ou `includes`. Il lit l'état, jamais les mots du modèle.
- Un contrôle doit être faux avant la demande. Sinon, il ne prouve rien.
- Facultatif : `start` (état de départ), `answers` (aux questions), `approve` (`false` refuse les cartes), `isGuard`.
- `isGuard` marque une capacité qui ne doit pas changer. Elle n'est jamais apprise. Un LoRA qui la perd est refusé.

## Trois besoins, trois réponses

| Besoin | Réponse |
|---|---|
| L'assistant ne connaît pas une règle ou une notice | Ajouter un document. Aucun entraînement. |
| L'assistant ne trouve pas une nouvelle action | Compléter sa fiche et son vocabulaire. Aucun entraînement. |
| L'assistant trouve l'action, mais choisit ou demande mal | Entraîner un LoRA. |

Une application doit marcher sans LoRA. Le LoRA vient en dernier.
