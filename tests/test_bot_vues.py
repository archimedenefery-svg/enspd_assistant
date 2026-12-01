"""Tests de l'étape 2 : textes et claviers du bot (sans connexion à Telegram)."""
import json
from datetime import date

import pytest
from sqlalchemy.orm import sessionmaker

from bot import vues
from bot.main import anonyme
from core import depot
from core.db import creer_moteur, init_db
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


def _callbacks(clavier):
    return [b.callback_data for ligne in clavier.inline_keyboard for b in ligne]


def test_menu_six_themes_deux_par_ligne(session):
    clavier = vues.clavier_menu(depot.themes(session))
    assert _callbacks(clavier) == ["th:INS", "th:FRA", "th:PRO", "th:CER", "th:ORI", "th:CAM"]
    assert all(len(l) <= 2 for l in clavier.inline_keyboard)


def test_callback_data_sous_64_octets(session):
    datas = _callbacks(vues.clavier_menu(depot.themes(session)))
    for f in depot.fiches_diffusables(session, mode_demo=True):
        f = depot.fiche_par_code(session, f.code, mode_demo=True)
        datas += _callbacks(vues.clavier_fiche(f, 999_999_999))
    assert all(len(d.encode()) <= 64 for d in datas)


def test_carte_brouillon_porte_l_avertissement(session):
    f = depot.fiche_par_code(session, "QR-PRO-002", mode_demo=True)
    texte = vues.carte_fiche(f)
    assert "pas encore validée" in texte and "Division de la scolarité" in texte


def test_carte_validee_affiche_valideur_et_date(session):
    f = session.query(FicheQR).filter_by(code="QR-PRO-002").one()
    f.statut, f.valideur, f.date_validation = Statut.VALIDEE, "Chef de la scolarité", date(2026, 12, 3)
    session.commit()
    texte = vues.carte_fiche(depot.fiche_par_code(session, "QR-PRO-002"))
    assert "Validé par Chef de la scolarité le 03/12/2026" in texte


def test_fiche_brouillon_introuvable_hors_demo(session):
    assert depot.fiche_par_code(session, "QR-PRO-002", mode_demo=False) is None


def test_html_echappe():
    assert "&lt;b&gt;" in vues.accueil("<b>", mode_demo=False)


def test_theme_vide_propose_retour(session):
    theme = next(t for t in depot.themes(session) if t.code == "CER")
    texte, clavier = vues.liste_fiches(theme, depot.fiches_du_theme(session, "CER", True))
    assert "Aucune information" in texte and _callbacks(clavier) == ["menu"]


def test_identifiant_anonymise():
    h = anonyme(123456789)
    assert len(h) == 64 and "123456789" not in h
