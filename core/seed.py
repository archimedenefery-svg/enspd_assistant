"""
Charge les données de démonstration (data/seed_demo.json) dans la base.

Usage :  python -m core.seed
Idempotent : relancer le script met à jour les fiches existantes (même code)
sans créer de doublons. Le statut d'une fiche déjà validée n'est jamais rétrogradé.
"""
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db import init_db, session_scope
from core.models import FicheQR, Formulation, Lieu, Service, Statut, Theme

FICHIER = Path(__file__).resolve().parent.parent / "data" / "seed_demo.json"


def charger(session: Session, donnees: dict) -> dict:
    compte = {"themes": 0, "services": 0, "fiches": 0}

    themes = {}
    for t in donnees["themes"]:
        obj = session.scalar(select(Theme).where(Theme.code == t["code"])) or Theme(code=t["code"])
        for k in ("nom_fr", "nom_en", "emoji", "ordre"):
            setattr(obj, k, t.get(k))
        session.add(obj)
        themes[t["code"]] = obj
        compte["themes"] += 1

    services = {}
    for s in donnees["services"]:
        obj = session.scalar(select(Service).where(Service.code == s["code"])) or Service(code=s["code"])
        for k in ("nom", "missions", "responsable", "horaires", "contact"):
            setattr(obj, k, s.get(k))
        if s.get("lieu"):                     # facultatif : bâtiment, étage, bureau, latitude, longitude
            obj.lieu = obj.lieu or Lieu()
            for k in ("batiment", "etage", "bureau", "latitude", "longitude"):
                setattr(obj.lieu, k, s["lieu"].get(k))
        session.add(obj)
        services[s["code"]] = obj
        compte["services"] += 1

    session.flush()

    for f in donnees["fiches"]:
        obj = session.scalar(select(FicheQR).where(FicheQR.code == f["code"]))
        if obj is None:
            obj = FicheQR(code=f["code"], statut=Statut.BROUILLON)
        elif obj.statut == Statut.VALIDEE:
            continue  # une fiche validée par le référent n'est pas écrasée par la démo
        obj.theme = themes[f["theme"]]
        obj.service = services.get(f.get("service"))
        obj.question_type = f["question_type"]
        obj.reponse_fr = f["reponse_fr"]
        obj.reponse_en = f.get("reponse_en")
        obj.source = "Équipe projet (démonstration, à valider)"
        # Mise à jour incrémentale : on garde les formulations déjà présentes,
        # on retire celles qui ont disparu du fichier, on ajoute les nouvelles.
        voulues = list(dict.fromkeys(f["formulations"]))
        for existante in list(obj.formulations):
            if existante.texte not in voulues:
                obj.formulations.remove(existante)
        deja = {x.texte for x in obj.formulations}
        obj.formulations.extend(Formulation(texte=t, langue="fr") for t in voulues if t not in deja)
        session.add(obj)
        compte["fiches"] += 1

    return compte


def main() -> None:
    init_db()
    donnees = json.loads(FICHIER.read_text(encoding="utf-8"))
    with session_scope() as s:
        c = charger(s, donnees)
    print(f"Base prête : {c['themes']} thèmes, {c['services']} services, {c['fiches']} fiches (statut brouillon).")


if __name__ == "__main__":
    main()
