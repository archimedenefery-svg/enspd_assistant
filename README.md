# ENSPD Assistant

Chatbot Telegram d'information et d'orientation des étudiants de l'ENSPD, avec une mini-app « Plans d'orientation ».
Projet de l'UE Gestion des Projets de Génie Logiciel (EPD-GIT-5052), 2026-2027.

Équipe : NGOMBOUL NGAMA Archimède (Scrum Master), BAROUNGA MAHAMAT Amine (Product Owner), AYONG NGOMBANG Julien.

## Structure

| Dossier | Contenu | Étape |
|---|---|---|
| `core/` | Modèle de données, connexion, règle de diffusion, chargement des données | 1 ✅ |
| `data/` | Données de démonstration (`seed_demo.json`) et base locale | 1 ✅ |
| `tests/` | Tests automatiques (`python -m pytest`) | 1 ✅ |
| `bot/` | Bot Telegram : menu, fiches, services, avis | 2 ✅ |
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
python -m pytest                 # doit afficher : 15 passed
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
