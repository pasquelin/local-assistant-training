# Entraînement

[English](../en/training.md) · **Français**

## Étapes

1. Mesurer le modèle d'origine.
2. Séparer les exemples en trois jeux : entraînement, réglage, contrôle. Toutes les traductions et variantes d'une demande restent dans le même jeu.
3. Entraîner un LoRA avec [MLX](https://github.com/ml-explore/mlx-lm) sur un Mac avec puce Apple.
4. Le convertir dans le format du moteur.
5. Mesurer à nouveau sur le jeu de contrôle, avec et sans le LoRA.
6. Le garder seulement s'il est meilleur, et si aucune autre capacité ne baisse.

## Identité d'un LoRA

Un LoRA marche seulement avec le modèle qui a servi à l'entraîner. Sa fiche donne :

- le modèle exact et son empreinte ;
- les exemples et les réglages employés, par leurs empreintes ;
- les mesures avant et après ;
- la licence.

Le moteur refuse un LoRA fait pour un autre modèle.

## Limites

- La conversion de MLX vers le moteur marche : voir l'[essai](https://github.com/pasquelin/local-assistant/blob/main/docs/fr/trials.md), et son code dans `trials/lora`.
- Un entraînement étroit abîme le reste. Dans cet essai, le modèle a appris une règle mais a oublié la capitale de l'Espagne. Le jeu de contrôle contient donc aussi des questions qui ne doivent pas changer.
- Entraîner sur un autre ordinateur lui envoie les exemples. Il faut alors un accord explicite.
