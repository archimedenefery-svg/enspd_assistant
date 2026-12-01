# ENSPD Assistant

Chatbot Telegram d'information et d'orientation des étudiants de l'ENSPD, avec une mini-app « Plans d'orientation ».
Projet de l'UE Gestion des Projets de Génie Logiciel (EPD-GIT-5052), 2026-2027.

Équipe : NGOMBOUL NGAMA Archimède (Scrum Master), BAROUNGA MAHAMAT Amine (Product Owner), AYONG NGOMBANG Julien.

## Structure

| Dossier | Contenu | Étape |
|---|---|---|
| `core/` | Modèle de données, connexion, règle de diffusion, chargement des données | 1 ✅ |
| `data/` | Données de démonstration (`seed_demo.json`), menu du bot (`menu.json`), base locale | 1 ✅ |
| `tests/` | Tests automatiques (`python -m pytest`) | 1 ✅ |
| `bot/` | Bot Telegram V1 : bannière, menu des démarches, niveau, fiches, services, avis | 2 ✅ |
| `nlp/` | Moteur de compréhension des questions | 3 |
| `admin/` | Interface d'administration + API | 4 |
| `miniapp/` | Mini-app « Plans d'orientation » | 5 |

## Installation (Windows, PowerShell dans VS Code)

```powershell
cd D:\ENSPD_ASSISTANT
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # puis ouvrir .env et coller le token du bot
python -m core.seed              # crée data\enspd.db avec les fiches de démonstration
python -m pytest                 # doit afficher : 28 passed
```

## Lancer le bot

```powershell
python -m bot.main               # arrêt : Ctrl+C
```

Un token ne peut être utilisé que par **un seul programme à la fois** : ne lance pas le bot sur deux PC en même temps (erreur « Conflict »).

## Règles importantes

- **Le fichier `.env` ne part jamais sur GitHub** (il contient le token du bot). Il est exclu par `.gitignore`.
- **Une fiche n'est servie que si elle est validée** par le référent administratif (statut `validee`).
  En `MODE_DEMO=1`, les brouillons sont servis avec un avertissement « non validé » : à passer à `0` avant la mise en service.
- Les éléments entre crochets dans les fiches (`[à valider]`) sont à remplacer par l'information officielle.

## Modifier le menu du bot

Le menu d'accueil est décrit dans `data/menu.json` : libellé et emoji de chaque bouton, fiches regroupées,
les 7 étapes du parcours guidé, l'adresse du portail SYSTHAG (`liens.systhag`, bouton masqué tant qu'elle est vide)
et la liste des niveaux. La liste `filieres` est vide en V1 : dès qu'elle sera remplie, la question de la filière
pourra être ajoutée. Relancer le bot après chaque modification.

## Évolutions de la base

Une colonne facultative ajoutée dans `core/models.py` est créée automatiquement dans une base existante
au démarrage (`init_db`). Pas besoin de supprimer `data\enspd.db`.
