# Suivre un entraînement

[English](../en/follow.md) · **Français**

Ce que chaque étape écrit, comment le lire, et que faire ensuite.

## Avant l'entraînement

`check` donne le nombre de scénarios de chaque jeu. `play` écrit une ligne par scénario :

```text
✓ extend-dune-en (12.4 s) Marie needs 10 more days for Dune
✗ who-has-en (9.8 s) Who has Dune?
    loans[id=l-1].seen is absent, expected: equal True
52 of 60 right
```

La ligne sous ✗ donne le contrôle qui a échoué. Garde ce premier total : c'est ton point de départ.

`prepare` finit par `83 answers to learn, 23 to tune` : 83 réponses à apprendre, 23 pour régler. Un exemple peut donner plusieurs réponses : une par étape du modèle.

## Pendant l'entraînement

```text
before the training: 0.115 on the tuning set
step 20: 0.140 learned, 0.085 tuning, 28.0 s per step
step 40: 0.113 learned, 0.094 tuning, 25.4 s per step
```

| Valeur | Sens |
|---|---|
| `learned` | Erreur sur les derniers exemples appris. Elle baisse presque toujours. |
| `tuning` | Erreur sur le jeu de réglage, qui n'est jamais appris. **C'est la valeur à suivre.** |
| `s per step` | Durée moyenne d'un pas depuis ce démarrage, mesures comprises |

Une erreur de 0 veut dire que le modèle écrirait exactement la réponse attendue. Compare ces valeurs seulement dans un même entraînement : d'autres exemples donnent d'autres valeurs. `learned` peut dépasser `tuning`, car les exemples ne sont pas les mêmes.

| Forme | Sens | Action |
|---|---|---|
| `tuning` baisse | Le modèle apprend le besoin | Attends |
| `tuning` remonte une fois | Variation normale | Attends |
| `tuning` monte pendant que `learned` baisse | Il apprend les exemples par cœur | Attends : l'entraînement s'arrête seul, et le meilleur moment est gardé |
| Les deux restent plates | Il n'apprend rien | Voir [quel réglage changer](settings.md#lequel-changer) |

Dans l'exemple ci-dessus, le meilleur moment est le pas 20. Si rien ne passe sous 0,085, le résultat est le LoRA du pas 20.

- Pour garder ces lignes dans un fichier, ajoute `2>&1 | tee training.log` après la commande.
- Rien ne s'affiche entre deux mesures. `state.json` donne la dernière.
- Ctrl+C enregistre, puis arrête. La même commande continue.
- Après une coupure de courant, la même commande continue depuis la dernière mesure.

## Fichiers

| Fichier | Écrit par | Contenu |
|---|---|---|
| `sets.json` | `check`, `play` | Jeu de chaque famille. Commite-le, et ne le change jamais à la main. |
| `examples/*.json` | `play`, `review` | Échanges, preuve, accord et son auteur |
| `data/train.jsonl`, `data/tune.jsonl` | `prepare` | Numéros des tokens à apprendre et à régler |
| `data/data.json` | `prepare` | Exemples utilisés, et modèles qui les ont écrits |
| `lora/state.json` | `train` | Pas atteint, et toutes les mesures |
| `lora/state.safetensors` | `train` | Ce qu'il faut pour continuer |
| `lora/adapters.safetensors` | `train` | Le meilleur moment, au format de MLX |
| `lora/lora.gguf` | `train` | Le même, au format du moteur |
| `lora/lora.json` | `train`, `compare` | Fiche du LoRA |
| `lora/measure.json` | `compare` | Chaque réponse, avec et sans le LoRA |

Les exemples et les fichiers d'entraînement peuvent contenir des données privées. Ne les publie pas.

## Fiche du LoRA

| Champ de `lora.json` | Contenu |
|---|---|
| `file`, `sha256` | Le LoRA et son empreinte |
| `model` | Nom du modèle d'origine, et empreinte du fichier GGUF du moteur |
| `license` | Donnée avec `--license` |
| `data` | Exemples utilisés, nombre de réponses, modèles qui les ont écrits |
| `training.options` | Tous les réglages de l'entraînement |
| `training.before`, `training.best` | Erreur avant, puis au meilleur moment, avec son pas |
| `training.steps` | Pas effectués |
| `measure` | `null` jusqu'à la comparaison, puis le verdict |

`measure` contient `isBetter` (meilleur ou non), `reason` (la raison d'un refus), `right` (demandes réussies avant et après), `seconds` (durée médiane avant et après), `scale`, et chaque scénario.

## Verdict

`compare` accepte un LoRA si ces deux faits sont vrais :

1. il donne plus de bonnes réponses sur des demandes jamais apprises ;
2. il ne perd aucune capacité marquée `isGuard`.

Sinon, la commande échoue et dit pourquoi. Une valeur `tuning` basse n'est pas une preuve : seul ce verdict en est une.

Avec peu de demandes dans le jeu de contrôle, une bonne réponse de plus peut être un hasard. Ajoute des familles de scénarios avant de croire une petite différence.

## Garder une trace

Pour chaque entraînement, garde `lora.json`, `measure.json`, et la raison de ton essai. La fiche contient déjà les réglages, les exemples et le résultat : deux entraînements se comparent encore des mois plus tard.

| Date | Raison | Changement | Réglage, avant → meilleur | Réussies, avant → après | Gardé |
|---|---|---|---|---|---|
| | | | | | |
