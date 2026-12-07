<p align="center">
<img src="assets/banner.png" alt="Maestro: the strongest model plans and reviews, smaller models build" width="100%">
</p>

<p align="center">
<a href="LICENSE"><img src="assets/badges/license.svg" alt="License: Apache-2.0"></a>
<a href="https://github.com/aezzatelashry/maestro/releases/latest"><img src="assets/badges/version.svg" alt="Latest version"></a>
<a href="https://code.claude.com"><img src="assets/badges/claude-code.svg" alt="Claude Code plugin and skill"></a>
</p>

<p align="center">
Orchestration multi-modèles attentive aux coûts pour Claude Code
</p>

**Language:** [English](README.md) | [العربية](README.ar.md) | Français | [Español](README.es.md) | [简体中文](README.zh-CN.md)

<!-- source-hash: 3a9a2483830e8ab5 -->

> Cette page est une traduction automatique qu'aucun francophone n'a relue. Le [README anglais](README.md) fait référence : si les deux versions diffèrent, c'est la version anglaise qui est juste.

**Maestro** est un plugin Claude Code. Le modèle le plus puissant dont vous disposez (Fable, ou Opus quand Fable n'est pas disponible) planifie, dirige et relit, et des modèles plus petits (Opus, Sonnet, Haiku) construisent. Chaque tâche va au plus petit modèle qui la réalise bien.

La plupart du travail d'implémentation n'a pas besoin du modèle le plus cher. La relecture et le jugement, si. Maestro garde les deux séparés.

Dernière version : **3.10.1** (2026-12-07). Les changements de chaque version sont dans [CHANGELOG.md](CHANGELOG.md).

## Fonctionnement

```mermaid
flowchart TD
    R["Votre demande"] --> A["Amplificateur d'idées<br>3 options"]
    A --> S["Reformulation<br>4 lignes, hypothèses"]
    S --> X["Prompt d'exécution<br>enregistré en fichier<br>(moyen ou grand)"]
    R -.->|"idea: ..."| C["Conseil<br>3 alternatives"]
    C -.->|"puis attend votre accord"| X
    X --> P["Maestro planifie"]
    R -->|"correctif ou petite modification"| P
    P --> O["Opus<br>logique difficile"]
    P --> M["Sonnet<br>développements courants"]
    P --> H["Haiku<br>travail mécanique"]
    O --> V["Maestro relit"]
    M --> V
    H --> V
    V --> D["Terminé, preuves à l'appui"]

    classDef maestro fill:#E8B04B,stroke:#101A2E,color:#101A2E,font-weight:bold
    classDef worker fill:#F4EBD9,stroke:#101A2E,color:#101A2E
    classDef io fill:#101A2E,stroke:#E8B04B,color:#F4EBD9
    class A,S,P,V maestro
    class C,O,M,H worker
    class R,X,D io
```

## La page de contrôle

![Page de contrôle de Maestro, vue Aujourd'hui, avec des données d'exemple](assets/dashboard.png)

Capture d'écran générée par `scripts/readme_assets.py` à partir du registre d'exemple dans `assets/sample/`. Les chiffres sont des données d'exemple, pas des mesures.

Une page locale pour voir et gérer Maestro sans ouvrir les fichiers à la main. Dites «لوحة الإدارة» (« panneau de gestion »), ou lancez `python3 scripts/ui.py` depuis le dossier du plugin (Windows : `py -3 scripts\ui.py`). Le serveur écoute uniquement sur `127.0.0.1` et n'établit aucune connexion sortante. Plus de détails dans [docs/control-page.md](docs/control-page.md).

## Installation

Deux méthodes. Choisissez-en une, pas les deux.

### A. En tant que plugin (recommandé)

Dans Claude Code :

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

Pour mettre à jour plus tard :

```
/plugin marketplace update maestro
```

Lancer : `/elashry-maestro:maestro`

### B. En tant que skill autonome

Le skill autonome s'appelle **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). Téléchargez `elashry-pro-maestro-skill.zip` depuis la [dernière version](https://github.com/aezzatelashry/maestro/releases/latest) et décompressez-le dans `~/.claude/skills/`, ou exécutez les commandes ci-dessous.

Pour mettre à jour, supprimez `~/.claude/skills/elashry-pro-maestro-skill` et recommencez.

macOS / Linux :

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

Windows (PowerShell) :

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

Lancer : `/elashry-pro-maestro-skill`

Maestro a besoin de Claude Code. Le plugin nécessite aussi Python 3.10 ou plus récent, bibliothèque standard uniquement. Voir [prérequis et installation](docs/requirements-and-install.md). Les hooks, qui écrivent le ledger, et les cinq agents fournis ne sont livrés qu'avec le plugin, pas avec la skill autonome.

## Premier usage

Dites « maestro » ou «المايسترو» (« le chef d'orchestre »), ou lancez la commande correspondant à votre mode d'installation. Tout le reste se dit en langage courant, sans commande à retenir.

- Avec une tâche, Maestro l'exécute. Avec une salutation ou sans demande précise, il affiche un menu de choix («القائمة», « le menu »).
- Toute demande qui construit quelque chose de nouveau passe d'abord par l'amplificateur d'idées : votre demande telle quelle, une version plus ambitieuse et un angle différent. «زي ما قلت» (« comme demandé ») l'exécute telle quelle.
- «فكرة: ...» (« idée : ... ») ou `idea: ...` lance le mode conseil : trois alternatives et un prompt d'exécution, puis il s'arrête pour attendre votre accord.
- «ورّيني الخطة الأول» (« montre-moi d'abord le plan ») donne uniquement le plan, sans exécutants tant que vous n'avez pas approuvé. «صرفنا قد إيه» (« combien avons-nous dépensé ») donne le rapport de dépenses et de qualité tiré du registre.

## Ce qu'il fait

| Mode | Ce qu'il fait | Détails |
|---|---|---|
| Planification et relecture | Évalue la taille de la demande, écrit un plan sous forme de tableau de tâches, oriente chaque tâche vers le plus petit modèle qui la réalise bien, et relit lui-même le travail : le diff et les vérifications, pas le rapport de l'exécutant | [modes](docs/modes.md) |
| Amplificateur d'idées | Toute demande qui construit quelque chose de nouveau : votre demande telle quelle, une version plus ambitieuse et un angle différent, chacun avec le procédé qui l'a produit, présentés comme des choix (`references/amplify.md`) | [modes](docs/modes.md) |
| Reformulation de la demande | «فهمت طلبك كده» (« voici comment j'ai compris votre demande ») en quatre lignes (objectif, livrable, limites, critère de fin) avec des hypothèses écrites ; il est conçu pour s'arrêter uniquement si une hypothèse fausse obligerait à refaire le travail, à envoyer quelque chose à l'extérieur, ou à faire quelque chose d'irréversible (`references/sharpen.md`) | [modes](docs/modes.md) |
| Prompt instantané | Un fichier de prompt d'exécution selon un modèle fixe (neuf sections, dont la livraison), sans conseil et sans second arrêt ; le fichier indique qu'il n'y a pas eu de critique indépendante (`references/templates/prompt.md`) | [modes](docs/modes.md) |
| Chaque message | Un hook rappelle au modèle, à chaque message, de le classer comme question, petite modification ou construction, et de commencer la réponse par une ligne d'état ; un seul objectif à la fois, les autres attendent dans une file, et il s'arrête avant tout travail hors de l'objectif que vous n'avez pas demandé. Un compteur d'exécution donne des estimations avec leur source écrite à côté (`references/every-message.md`) ; ce sont des instructions données au modèle, non essayées en usage réel, et `{"every_message": false}` les désactive | [modes](docs/modes.md) |
| Mode conseil | Une idée devient trois alternatives et un prompt d'exécution, avec trois tailles : rapide, standard et complète | [conseil](docs/council.md) |
| Documents | Réponses à appel d'offres, soumissions techniques, rapports de projet, présentations et bordereaux de quantités. Chaque chiffre est relié à sa source, et rien n'est inventé | [modes](docs/modes.md) |
| Page de contrôle | Une page locale pour le registre, les idées, vos règles et la vérification de l'installation | [page de contrôle](docs/control-page.md) |
| Registre et rapport | Chaque exécution de sous-agent est enregistrée par un hook sous forme d'une ligne dans `~/.claude/maestro/ledger.jsonl` ; le rapport résume par modèle et par type | [registre](docs/ledger.md) |
| Inventaire | Une liste en lecture seule des plugins, skills, serveurs MCP et hooks installés | [inventaire](docs/inventory.md) |

## Documentation

Chaque page existe aussi en arabe, sous `docs/ar/`. Les autres langues renvoient vers les pages en anglais.

| Page | Contenu | Arabe |
|---|---|---|
| [Ce qu'il fait et comment l'utiliser](docs/modes.md) | Chaque mode et les mots qui le déclenchent | [ar](docs/ar/modes.md) |
| [Mode conseil](docs/council.md) | Tailles, sièges, coût mesuré | [ar](docs/ar/council.md) |
| [Page de contrôle](docs/control-page.md) | Sections, sécurité, ce qu'elle peut écrire | [ar](docs/ar/control-page.md) |
| [Registre et rapport](docs/ledger.md) | Les commandes du registre, couverture de Fable, priorités | [ar](docs/ar/ledger.md) |
| [Inventaire](docs/inventory.md) | Ce que l'inventaire liste et le bloc « à voir » | [ar](docs/ar/inventory.md) |
| [Prérequis et installation](docs/requirements-and-install.md) | Prérequis et les deux méthodes d'installation | [ar](docs/ar/requirements-and-install.md) |
| [Hooks](docs/hooks.md) | Les quatre hooks, comment les désactiver, la ligne d'état | [ar](docs/ar/hooks.md) |
| [Fichiers et fichiers privés](docs/files.md) | Ce que contient le dépôt et `~/.claude/maestro/` | [ar](docs/ar/files.md) |
| [Limites connues](docs/limitations.md) | La liste complète | [ar](docs/ar/limitations.md) |
| [Si vous venez de fable-conductor](docs/migrating.md) | Passer depuis l'ancien skill retiré | [ar](docs/ar/migrating.md) |

## Limites connues

- Plusieurs modes sont des instructions données au modèle, pas du code qui les impose. L'amplificateur d'idées, la reformulation de la demande, le prompt instantané et la mise à jour « chaque message » n'ont pas été essayés en usage réel, et les modes menu, plan seul, watch, dashboard, audit, profil du propriétaire et evolve n'ont pas été exécutés de bout en bout.
- Les hooks enregistrent et informent ; ils ne peuvent pas obliger le modèle à utiliser un outil ni à suivre une règle.
- Windows : la suite de tests complète a tourné sur un runner Windows de GitHub Actions le 2026-12-07 (Python 3.10, 3.12 et 3.14), et les hooks ont été essayés à la main sur une seule machine Windows 11. Non testés : une vraie machine Windows en usage quotidien, un dossier sur OneDrive ou un partage réseau, un antivirus qui verrouille les fichiers, et macOS. Les vérifications ne tournent que sur Windows.
- Les traductions autres que l'anglais et l'arabe sont des traductions automatiques que personne parlant la langue n'a relues. L'anglais fait référence.

352 tests automatisés s'exécutent sous Windows dans GitHub Actions, ainsi que `ruff check` et `ruff format --check`. La liste complète est dans [docs/limitations.md](docs/limitations.md).

## Licence

Copyright 2026 Ahmed Elashry. Sous licence [Apache License 2.0](LICENSE).

Vous pouvez utiliser, modifier et partager Maestro, y compris à des fins commerciales. Si vous partagez une copie ou une version modifiée, vous devez :

- inclure les fichiers [LICENSE](LICENSE) et [NOTICE](NOTICE), qui portent le nom de l'auteur ;
- signaler les fichiers que vous avez modifiés.
