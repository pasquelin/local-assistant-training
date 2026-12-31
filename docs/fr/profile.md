# Profil

[English](../en/profile.md) · **Français**

Un profil décrit une application. Il vit dans le dépôt de cette application. Le format ci-dessous est une proposition.

| Partie | Contenu | Employée par |
|---|---|---|
| Actions | Nom, but, valeurs, dangers | Moteur et atelier |
| Vocabulaire | Mots et phrases que les personnes emploient | Moteur |
| Documents | Pages que l'assistant peut citer | Moteur |
| Scénarios | Demande, étapes, résultat attendu | Atelier |
| Lancement | Comment ouvrir l'application dans la machine virtuelle | Atelier |
| Exemples | Échanges prouvés et relus | Atelier |
| LoRA | L'ajout entraîné, avec ses mesures | Moteur |

## Trois besoins, trois réponses

| Besoin | Réponse |
|---|---|
| L'assistant ne connaît pas une règle ou une notice | Ajouter un document. Aucun entraînement. |
| L'assistant ne trouve pas une nouvelle action | Compléter sa fiche et son vocabulaire. Aucun entraînement. |
| L'assistant trouve l'action, mais choisit ou demande mal | Entraîner un LoRA. |

Une application doit marcher sans LoRA. Le LoRA vient en dernier.
