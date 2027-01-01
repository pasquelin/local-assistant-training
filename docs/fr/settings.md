# Réglages

[English](../en/settings.md) · **Français**

Commence avec les valeurs par défaut. Change un seul réglage à la fois, puis compare : avec deux changements, personne ne sait lequel a aidé.

Les réglages sont à trois endroits :

| Endroit | Décide |
|---|---|
| Les options d'une commande, sur cette page | Comment le LoRA est entraîné et comparé |
| [`profile.json`](profile.md) | Ce que l'application fournit, et sa machine virtuelle |
| `engine.json`, donné avec `--settings` | Comment le moteur répond : voir [ses réglages](https://github.com/pasquelin/local-assistant/blob/main/docs/fr/settings.md) |

## Entraînement

Options de `train`. Un token est un morceau de mot : environ 4 lettres en anglais, 3 en français.

| Option | Défaut | Ce que c'est | Plus haut | Plus bas |
|---|---|---|---|---|
| `--steps` | 300 | Nombre maximal de pas. Un pas apprend une réponse. | Plus long. `--patience` peut l'arrêter avant. | Le modèle peut ne pas assez apprendre |
| `--rate` | 2e-05 | Taille de la correction à chaque pas | Apprend plus vite, oublie plus, peut diverger | Plus lent et plus sûr |
| `--layers` | 8 | Nombre de couches qui apprennent, à partir de la dernière | Apprend plus, demande plus de mémoire et de temps | Plus rapide, change moins le modèle |
| `--rank` | 8 | Taille de l'ajout dans chaque couche | Apprend des cas plus fins, fichier plus gros, apprend plus facilement par cœur | Plus simple et plus petit |
| `--scale` | 8.0 | Force de l'ajout pendant l'entraînement | Effet plus fort pour le même pas | Effet plus faible |
| `--tail` | 64 | Tokens avant la réponse qui participent aussi à l'apprentissage | Se sert plus de la demande, plus lent, plus de mémoire | Plus rapide |
| `--every` | 25 | Pas entre deux mesures sur le jeu de réglage | Moins de mesures, plus rapide, meilleur moment moins précis | Plus précis, plus lent |
| `--patience` | 4 | Mesures de suite sans progrès avant l'arrêt | Attend plus longtemps | S'arrête plus tôt |
| `--seed` | 42 | Ordre des exemples et départ de l'ajout | Un autre nombre donne un autre essai, pas un meilleur | |

Un passage complet lit chaque réponse une fois. Avec 83 réponses à apprendre, 300 pas font environ 3,6 passages.

Ces options sont obligatoires et n'ont pas de valeur par défaut :

| Option | Ce que c'est |
|---|---|
| `--base` | Dossier du modèle d'origine, pas un fichier GGUF |
| `--model` | Fichier GGUF du même modèle, celui que le moteur utilise. Son empreinte va dans la fiche. |
| `--converter` | Dossier de llama.cpp |
| `--to` | Dossier du résultat. Un dossier par entraînement. |
| `--license` | Licence du LoRA, écrite dans sa fiche |

Si une option, les exemples ou le modèle change, c'est un autre entraînement : choisis un autre `--to`.

## Lequel changer

| Ce que tu vois | Essaie, dans cet ordre |
|---|---|
| La valeur de réglage ne baisse jamais | Plus d'exemples de demandes ratées, puis `--rate 5e-5`, puis `--layers 16` |
| Elle baisse, puis remonte | Rien : le meilleur moment est gardé. Ensuite plus de familles de scénarios, ou `--rank 4` |
| `the training diverges` | `--rate 1e-5` |
| Le LoRA est refusé car il a perdu une capacité | `--rate 1e-5`, puis `--layers 4`, puis `compare --scale 0.5` |
| Le LoRA est refusé car il ne répond pas mieux | Plus d'exemples de ce besoin. Un réglage remplace rarement des exemples. |
| Le Mac n'a plus de mémoire | `--layers 4`, puis `--tail 32`. Ferme les autres programmes. |

Les valeurs de ce tableau sont des points de départ, pas des résultats mesurés : seul `compare` décide.

## Comparaison

| Option de `compare` | Défaut | Ce que c'est |
|---|---|---|
| `--scale` | 1.0 | Force du LoRA dans le moteur : 0.5 pour la moitié, 1 comme à l'entraînement. Le verdict ne vaut que pour cette valeur. |
| `--lora` | Obligatoire | Dossier écrit par `train` |

## Lieux et machines

Options de `play` et de `compare`.

| Option | Défaut | Ce que c'est |
|---|---|---|
| `--settings` | Réglages du moteur par défaut | Fichier JSON du moteur |
| `--machine` | Cet ordinateur | Image d'une machine virtuelle |
| `--put` | Rien | Autres fichiers à copier dans la machine. Demande `--machine` |
| `--seconds` | 900 | Temps le plus long pour une réponse. Augmentez-le si l’ordinateur est lent ou occupé : une réponse en retard est un échec. `compare` s’arrête sans verdict si la réponse sans le LoRA est en retard, ou si une autre étape est en retard. De 1 à 86400 |
| `--keep-machine` | Non | Garde la machine après un échec. Demande `--machine` |
| `--only` | Tous les scénarios | Noms de scénarios, pour `play` |
| `--set` | Tous les jeux | `train`, `tune` ou `control`, pour `play` |

Dans `profile.json`, `machine.memory` donne la mémoire de la machine en Go : 8 par défaut. Donne plus si le moteur et ses modèles ne tiennent pas.

## Relecture

| Option | Défaut | Ce que c'est |
|---|---|---|
| `--base` | Obligatoire | Dossier du modèle d'origine, pour lire ses mots. Aussi pour `prepare`. |
| `--page` | Non | Relit dans une page de cet ordinateur, pas dans le terminal |
| `--reviewer` | Nom de la session | Nom écrit avec l'accord |
| `--version` | Demandée à l'application | Version de l'application, une par profil. Aussi pour `prepare`. |

## Valeurs fixes

Elles sont dans le code, pas dans une option.

| Valeur | Quantité |
|---|---|
| Part de chaque jeu | 70 % pour apprendre, 15 % pour régler, 15 % pour comparer. Par famille, jamais par demande. |
| Durée maximale d'une commande, sauf une réponse | `install` 30 min, `start` 5 min, `reset` 2 min, les autres 1 min |
| Ouverture d'une machine, copie de ses fichiers | 10 min, 30 min |
| Place libre demandée | 2 Go pour un entraînement, 20 Go pour une machine |
| Mémoire demandée par un entraînement | 1,5 fois le poids du modèle, plus 4 Go. Le total doit tenir dans les trois quarts de la mémoire du Mac. |
