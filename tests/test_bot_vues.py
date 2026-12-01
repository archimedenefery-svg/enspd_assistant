"""Tests du bot V1 : menu, textes et claviers (sans connexion à Telegram)."""
import json
from datetime import date

import pytest
from sqlalchemy.orm import sessionmaker

from bot import vues
from bot.main import MENU, anonyme, bouton_retour, ecran_parcours, ecran_rubrique, longueur_visible
from bot.menu import charger
from core import depot
from core.db import creer_moteur, init_db
from core.models import FicheQR, Lieu, Statut
from core.seed import FICHIER, charger as charger_seed


@pytest.fixture
def session(monkeypatch):
    moteur = creer_moteur("sqlite:///:memory:")
    init_db(moteur)
    fabrique = sessionmaker(bind=moteur, expire_on_commit=False)
    s = fabrique()
    charger_seed(s, json.loads(FICHIER.read_text(encoding="utf-8")))
    s.commit()
    # le bot enregistre les interactions dans sa propre session : on la redirige vers la base de test
    import bot.main as bm
    from core import db
    monkeypatch.setattr(bm, "session_scope", lambda: db.session_scope(fabrique))
    yield s
    s.close()


def _callbacks(clavier):
    return [b.callback_data for ligne in clavier.inline_keyboard for b in ligne]


def test_menu_json_valide_et_fiches_existantes(session):
    menu = charger()
    codes = {f.code for f in session.query(FicheQR)}
    for r in menu.rubriques:
        assert set(r.fiches) <= codes, r.code
    assert [r.code for r in menu.rubriques] == ["PAR", "INS", "MAT", "SYS", "QUI", "DOC", "BUR", "AUT", "PRF"]
    assert {e.fiche for e in menu.parcours} <= codes and menu.fin_parcours in codes


def test_menu_deux_boutons_par_ligne():
    clavier = vues.clavier_menu(MENU)
    assert all(len(l) <= 2 for l in clavier.inline_keyboard)
    assert [len(l) for l in clavier.inline_keyboard] == [1, 2, 2, 2, 2]   # parcours en pleine largeur
    assert _callbacks(clavier)[0] == "ru:PAR"


def test_boutons_sans_couleur():
    """Style épuré : aucun bouton coloré."""
    claviers = [vues.clavier_menu(MENU), vues.clavier_niveaux(MENU)]
    assert all(b.style is None for k in claviers for l in k.inline_keyboard for b in l)


def test_callback_data_sous_64_octets(session):
    datas = _callbacks(vues.clavier_menu(MENU)) + _callbacks(vues.clavier_niveaux(MENU))
    for r in MENU.rubriques:
        ecran = ecran_rubrique(session, r.code, "Test", 1)
        datas += _callbacks(ecran[1])
    for f in depot.fiches_diffusables(session, mode_demo=True):
        f = depot.fiche_par_code(session, f.code, mode_demo=True)
        datas += _callbacks(vues.clavier_fiche(f, 999_999_999, bouton_retour("rQUI")))
    assert all(len(d.encode()) <= 64 for d in datas)


def test_rubrique_a_une_fiche_l_affiche_directement(session):
    texte, _ = ecran_rubrique(session, "MAT", "Test", 1)
    assert "matricule" in texte.lower() and "Service" in texte


def test_rubrique_quitus_liste_quatre_questions(session):
    texte, clavier = ecran_rubrique(session, "QUI", "Test", 1)
    assert len([d for d in _callbacks(clavier) if d.startswith("fi:")]) == 4
    assert all(d.endswith(":rQUI") for d in _callbacks(clavier) if d.startswith("fi:"))


def test_autres_sujets_contient_les_cinq_themes_de_l_engagement(session):
    _, clavier = ecran_rubrique(session, "AUT", "Test", 1)
    assert [d for d in _callbacks(clavier) if d.startswith("th:")] == ["th:INS", "th:FRA", "th:PRO", "th:CER", "th:ORI"]


def test_profil_niveau(session):
    h = anonyme(42)
    assert depot.profil(session, h) is None
    depot.enregistrer_profil(session, h, niveau="N3")
    session.commit()
    assert depot.profil(session, h).niveau == "N3"
    assert "Niveau 3" in vues.accueil("A", False, MENU.niveaux["N3"])


def test_carte_brouillon_porte_l_avertissement(session):
    texte = vues.carte_fiche(depot.fiche_par_code(session, "QR-PRO-002", mode_demo=True))
    assert "pas encore validée" in texte and "Division de la scolarité" in texte


def test_carte_validee_affiche_valideur_et_date(session):
    f = session.query(FicheQR).filter_by(code="QR-PRO-002").one()
    f.statut, f.valideur, f.date_validation = Statut.VALIDEE, "Chef de la scolarité", date(2026, 12, 3)
    session.commit()
    assert "Validé par Chef de la scolarité le 03/12/2026" in vues.carte_fiche(depot.fiche_par_code(session, "QR-PRO-002"))


def test_fiche_brouillon_introuvable_hors_demo(session):
    assert depot.fiche_par_code(session, "QR-PRO-002", mode_demo=False) is None


def test_les_cartes_tiennent_sous_la_banniere(session):
    """Sous la bannière, le texte est une légende de photo : 1024 caractères maximum."""
    for f in depot.fiches_diffusables(session, mode_demo=True):
        assert longueur_visible(vues.carte_fiche(depot.fiche_par_code(session, f.code, True))) <= 1024, f.code


def test_html_echappe():
    assert "&lt;b&gt;" in vues.accueil("<b>", mode_demo=False)


def test_identifiant_anonymise():
    h = anonyme(123456789)
    assert len(h) == 64 and "123456789" not in h


# ---------------------------------------------------------------- parcours guidé
def test_parcours_choix_puis_etapes(session):
    texte, clavier = ecran_rubrique(session, "PAR", "Test", 5)
    assert "Où en es-tu" in texte and _callbacks(clavier)[0] == "pa:1"
    texte, clavier = ecran_parcours(session, "pa:4", 5)[0]
    assert "Étape 4/7" in texte and "▰▰▰▱▱▱▱" in texte and "SYSTHAG" in texte
    assert "pa:ok:4" in _callbacks(clavier) and "pa:3" in _callbacks(clavier)


def test_parcours_memorise_et_reprend(session):
    (texte, _), fini = ecran_parcours(session, "pa:ok:4", 5)
    session.commit()
    assert not fini and "Étape 5/7" in texte
    _, clavier = ecran_rubrique(session, "PAR", "Test", 5)
    assert _callbacks(clavier)[0] == "pa:5"          # bouton « Reprendre à l'étape 5 »
    assert "✅" in clavier.inline_keyboard[1][0].text  # étape 1 cochée


def test_parcours_fin(session):
    (texte, clavier), fini = ecran_parcours(session, "pa:ok:7", 9)
    assert fini and "terminé" in texte and "voter" in texte


def test_toutes_les_etapes_tiennent_sous_la_banniere(session):
    for n in range(1, 8):
        texte, _ = ecran_parcours(session, f"pa:{n}", 1)[0]
        assert longueur_visible(texte) <= 1024


# ---------------------------------------------------------------- fonctions natives
def test_boutons_copier_et_carte(session):
    from core.models import Service
    svc = session.query(Service).filter_by(code="DSE").one()
    cb = _callbacks(vues.clavier_service(svc))
    assert "lo:DSE" not in cb                                   # pas de GPS : pas de carte
    textes = [b.text for l in vues.clavier_service(svc).inline_keyboard for b in l]
    assert "📋 Copier le contact" in textes                    # contact@enspd-udo.cm est copiable
    svc.lieu = Lieu(batiment="B", latitude=4.05, longitude=9.70)
    session.commit()
    assert "lo:DSE" in _callbacks(vues.clavier_service(svc))
    vide = session.query(Service).filter_by(code="CINFO").one()  # contact « [à valider] »
    assert "📋 Copier le contact" not in [b.text for l in vues.clavier_service(vide).inline_keyboard for b in l]


def test_reponse_longue_repliable():
    assert vues.corps_reponse("x" * 400).startswith("<blockquote expandable>")
    assert "blockquote" not in vues.corps_reponse("court")


def test_migration_ajoute_les_colonnes(tmp_path):
    """Une base créée avant l'ajout d'une colonne la reçoit au démarrage, sans perte de données."""
    from sqlalchemy import create_engine, inspect, text
    url = f"sqlite:///{tmp_path / 'ancienne.db'}"
    e = create_engine(url)
    with e.begin() as c:
        c.execute(text("CREATE TABLE profil (utilisateur_hash VARCHAR(64) PRIMARY KEY, niveau VARCHAR(10))"))
        c.execute(text("INSERT INTO profil VALUES ('abc', 'N3')"))
    init_db(e)
    assert "etape" in {col["name"] for col in inspect(e).get_columns("profil")}
    with e.begin() as c:
        assert c.execute(text("SELECT niveau FROM profil")).scalar() == "N3"
