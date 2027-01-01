# Utiliser

[English](../en/use.md) · **Français**

Rien ne démarre seul. Chaque étape est une commande.

## Installer

L'atelier demande Python 3.12. L'entraînement demande un Mac avec une puce Apple.

```bash
git clone https://github.com/pasquelin/local-assistant-training
cd local-assistant-training
python3.12 -m venv .venv
.venv/bin/pip install -e '.[train,convert]'
```

Il faut aussi :

- le moteur, version 0.3 ou plus récente, avec ses modèles ;
- les fichiers d'origine du modèle à entraîner : pour le modèle par défaut, [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B), 9,3 Go ;
- le dossier de [llama.cpp](https://github.com/ggml-org/llama.cpp), dans une version qui lit ce modèle.

## Étapes

| Étape | Commande |
|---|---|
| Contrôler le [profil](profile.md), et voir les trois jeux | `local-assistant-training check PROFIL` |
| Jouer les scénarios, et prouver les résultats | `local-assistant-training play PROFIL --settings moteur.json` |
| Relire chaque exemple prouvé | `local-assistant-training review PROFIL --base MODÈLE --page` |
| Écrire les jeux d'entraînement et de réglage | `local-assistant-training prepare PROFIL --base MODÈLE --to donnees` |
| Entraîner, puis convertir | `local-assistant-training train donnees --base MODÈLE --model MOTEUR.gguf --converter LLAMA --to lora --license LICENCE` |
| Comparer, avec et sans | `local-assistant-training compare PROFIL --lora lora --settings moteur.json` |

- `moteur.json` contient les [réglages du moteur](https://github.com/pasquelin/local-assistant/blob/main/docs/fr/settings.md).
- `prepare` met de côté, et nomme, chaque exemple refusé ou raté. Un seul exemple sans relecture valide arrête tout.
- `prepare` et `compare` acceptent plusieurs profils : le LoRA est alors commun à ces applications.
- Ctrl+C arrête un entraînement. La même commande le continue.
- `compare` affiche les réglages à donner au moteur, seulement si le LoRA est meilleur.

## Des exemples là où le modèle échoue

Un modèle n'apprend rien de ses propres bonnes réponses. Les exemples utiles viennent des demandes où il échoue. Joue ces scénarios avec un modèle plus fort de la même famille, puis relis-les :

```bash
local-assistant-training play PROFIL --only SCÉNARIO --settings plus-fort.json
```

L'atelier refuse un modèle qui n'a pas les mêmes mots que le modèle à entraîner. Vérifie aussi que sa licence permet cet usage.

## Relire

- Dans le terminal sans `--page`. Avec `--page`, dans une page que seul cet ordinateur peut ouvrir.
- Tu peux corriger un texte. Tu ne peux pas changer l'appel d'une action : la preuve ne serait plus vraie.
- Chaque changement annule l'accord précédent. Rejouer un scénario remplace son exemple, avec ses corrections.
- `--reviewer NOM` donne le nom écrit avec l'accord. `EDITOR` choisit l'éditeur de texte du terminal.
- Si l'application ne tourne pas sur cet ordinateur, donne sa version avec `--version`.

## Machine virtuelle

Ajoute `--machine IMAGE` à `play` ou à `compare`. L'image doit déjà être sur l'ordinateur : l'atelier ne la télécharge jamais.

| Système | Outil | Image | Essayé |
|---|---|---|---|
| Linux | [Tart](https://tart.run), sur un Mac | `ghcr.io/cirruslabs/ubuntu:latest` | Oui |
| macOS | Tart, sur un Mac | `ghcr.io/cirruslabs/macos-tahoe-base:latest` | **Non** |
| Windows | [QEMU](https://www.qemu.org) | La tienne, avec ta licence : voir [`qemu.py`](../../workshop/machines/qemu.py) | **Non** |

Pour obtenir une image Tart : `TART_HOME=~/.cache/local-assistant-training/vm tart pull IMAGE`.

- Une machine garde son accès au réseau. N'y mets que des données fictives.
- `--put FICHIER…` copie d'autres fichiers à côté du profil : le moteur, ses modèles.
- `--keep-machine` garde la machine après un échec, pour la regarder.
