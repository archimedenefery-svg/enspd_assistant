"""
Tests de l'étape 1 : base de données, données de démonstration, règle de diffusion.
Lancer :  python -m pytest
"""
import json
from datetime import date

import pytest
from sqlalchemy.orm import sessionmaker

from core.db import creer_moteur, init_db
from core.depot import fiches_diffusables, fiches_du_theme, themes
from core.models import FicheQR, Statut
from core.seed import FICHIER, charger


@pytest.fixture
def session():
    moteur = creer_moteur("sqlite:///:memory:")
    init_db(moteur)
    s = sessionmaker(bind=moteur)()
    charger(s, json.loads(FICHIER.read_text(encoding="utf-8")))
    s.commit()
    yield s
    s.close()


def test_donnees_demo_chargees(session):
    assert [t.code for t in themes(session)] == ["INS", "FRA", "PRO", "CER", "ORI", "CAM"]
    assert session.query(FicheQR).count() == 11


def test_chaque_fiche_a_au_moins_5_formulations(session):
    for f in session.query(FicheQR):
        assert len(f.formulations) >= 5, f.code


def test_demo_tout_en_brouillon(session):
    assert {f.statut for f in session.query(FicheQR)} == {Statut.BROUILLON}


def test_R5_brouillon_jamais_servi_hors_demo(session):
    """Recette R5 : une fiche au statut brouillon n'est jamais servie par le bot."""
    assert fiches_diffusables(session, mode_demo=False) == []
    f = session.query(FicheQR).filter_by(code="QR-PRO-002").one()
    f.statut, f.valideur, f.date_validation = Statut.VALIDEE, "Référent test", date(2026, 12, 1)
    session.commit()
    assert [x.code for x in fiches_diffusables(session, mode_demo=False)] == ["QR-PRO-002"]


def test_archivee_jamais_servie_meme_en_demo(session):
    f = session.query(FicheQR).filter_by(code="QR-INS-001").one()
    f.statut = Statut.ARCHIVEE
    session.commit()
    assert "QR-INS-001" not in [x.code for x in fiches_diffusables(session, mode_demo=True)]


def test_seed_idempotent_et_respecte_la_validation(session):
    f = session.query(FicheQR).filter_by(code="QR-FRA-002").one()
    f.statut, f.reponse_fr = Statut.VALIDEE, "Texte validé par le référent."
    session.commit()
    charger(session, json.loads(FICHIER.read_text(encoding="utf-8")))
    session.commit()
    assert session.query(FicheQR).count() == 11
    assert session.query(FicheQR).filter_by(code="QR-FRA-002").one().reponse_fr == "Texte validé par le référent."


def test_fiches_par_theme(session):
    assert len(fiches_du_theme(session, "INS", mode_demo=True)) == 5
    assert fiches_du_theme(session, "INS", mode_demo=False) == []
