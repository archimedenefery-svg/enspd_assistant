"""
Configuration lue dans le fichier .env (jamais versionné : il contient le token du bot).
Copier .env.example en .env puis remplir les valeurs.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(RACINE / 'data' / 'enspd.db').as_posix()}"
SEUIL_CONFIANCE = float(os.getenv("SEUIL_CONFIANCE", "0.60"))

# Mode démonstration : le bot sert aussi les fiches BROUILLON, avec un bandeau
# « non validé ». À désactiver (0) dès que le référent a validé les fiches.
MODE_DEMO = os.getenv("MODE_DEMO", "1") == "1"

# Sel utilisé pour anonymiser l'identifiant Telegram dans les statistiques (BNF-08).
# Mettre une longue chaîne aléatoire dans .env et ne plus la changer.
HASH_SEL = os.getenv("HASH_SEL", "changer-ce-sel")
