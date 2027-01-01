<div align="center">

# local-assistant-training

### Mesure, prouve et entraîne le modèle de ton assistant, sur ton propre ordinateur.

[![Status](https://img.shields.io/badge/status-first%20version-d97757)](docs/fr/decisions.md)
[![Docs](https://github.com/pasquelin/local-assistant-training/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/pasquelin/local-assistant-training/actions/workflows/docs.yml)
[![MLX](https://img.shields.io/badge/training-MLX%20LoRA-2b2d30)](docs/fr/training.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-1e6fbf)](LICENSE)

**[English](README.md)** · **Français**

**[Documentation](docs/fr/README.md)** · **[Utiliser](docs/fr/use.md)** · **[Boucle](docs/fr/loop.md)** · **[Décisions](docs/fr/decisions.md)** · **[Issues](https://github.com/pasquelin/local-assistant-training/issues)**

</div>

---

> **État : première version, depuis le code.** Toute la chaîne marche sur un Mac avec une puce Apple. Les machines virtuelles sont essayées avec Linux, pas avec macOS ni Windows.

## Ce qu'il fait

Ceci est l'atelier de [local-assistant](https://github.com/pasquelin/local-assistant). Le moteur répond aux personnes. L'atelier améliore son modèle :

1. il joue des scénarios dans la vraie application, dans une machine virtuelle jetable ;
2. il garde les échanges dont le résultat est prouvé ;
3. une personne les relit ;
4. il entraîne un petit ajout au modèle, appelé LoRA ;
5. il compare le modèle avec et sans cet ajout, sur des questions jamais vues.

Une application n'a pas besoin de l'atelier pour tourner. Elle reçoit seulement le moteur et, si c'est utile, un LoRA.

## Un atelier, plusieurs applications

Chaque application garde son **profil** dans son propre dépôt : scénarios, exemples, résultats et LoRA. Ce dépôt ne contient aucune donnée d'une application. Voir le [profil](docs/fr/profile.md).

## Licence

[MIT](LICENSE)
