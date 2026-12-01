"""
Textes et claviers du bot (fonctions pures, testées sans Telegram).

Style épuré : boutons neutres (couleur du thème Telegram de l'utilisateur),
la seule touche graphique est la bannière d'accueil aux couleurs de l'ENSPD.

Format des callback_data (64 octets max imposés par Telegram) :
  menu                 retour au menu
  ru:<CODE>            rubrique du menu d'accueil
  th:<CODE_THEME>      liste des fiches d'un thème (rubrique « Autres sujets »)
  fi:<CODE_FICHE>:<origine>  affiche une fiche (origine rXXX = rubrique, tXXX = thème)
  sv:<CODE_SERVICE>    affiche un service
  ni:<CODE_NIVEAU>     choix du niveau (ni:- = passer)
  av:<id>:<1|-1>       avis utile / pas utile
"""
from html import escape

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K

from bot.menu import Menu, Rubrique
from core.models import FicheQR, Service, Statut, Theme

AVERTISSEMENT_DEMO = "⚠️ <i>Version de démonstration : informations pas encore validées par l'administration.</i>"
RETOUR_MENU = B("🏠 Menu", callback_data="menu")


# ---------------------------------------------------------------- accueil et profil
def accueil(prenom: str | None, mode_demo: bool, niveau: str | None = None) -> str:
    salut = f"Bonjour {escape(prenom)} 👋" if prenom else "Bonjour 👋"
    lignes = [f"<b>{salut}</b>",
              "Je suis <b>ENSPD Assistant</b>. Choisis une démarche ou écris ta question :"]
    if niveau:
        lignes += ["", f"👤 {escape(niveau)}"]
    if mode_demo:
        lignes += ["", AVERTISSEMENT_DEMO]
    return "\n".join(lignes)


def clavier_menu(menu: Menu) -> K:
    boutons = [B(r.bouton, callback_data=f"ru:{r.code}") for r in menu.rubriques]
    return K([boutons[i:i + 2] for i in range(0, len(boutons), 2)])   # 2 boutons par ligne


def question_niveau(prenom: str | None, premiere_fois: bool) -> str:
    salut = f"<b>Bonjour {escape(prenom)} 👋</b>\n" if (prenom and premiere_fois) else ""
    intro = ("Je suis <b>ENSPD Assistant</b>. Pour t'orienter au mieux, une seule question :\n\n"
             if premiere_fois else "")
    return f"{salut}{intro}<b>En quel niveau es-tu ?</b>\n<i>Je ne te demande rien d'autre.</i>"


def clavier_niveaux(menu: Menu) -> K:
    boutons = [B(lib, callback_data=f"ni:{code}") for code, lib in menu.niveaux.items()]
    lignes = [boutons[i:i + 2] for i in range(0, len(boutons), 2)]
    lignes.append([B("Passer", callback_data="ni:-")])
    return K(lignes)


# ---------------------------------------------------------------- listes
def liste_fiches(titre: str, fiches: list[FicheQR], retour: B = RETOUR_MENU, origine: str = "") -> tuple[str, K]:
    """origine (ex. « rQUI », « tPRO ») est transmis à la fiche pour son bouton retour."""
    if not fiches:
        return (f"<b>{escape(titre)}</b>\n\nAucune information disponible pour le moment.", K([[retour]]))
    lignes = [[B(f.question_type, callback_data=f"fi:{f.code}:{origine}")] for f in fiches]
    lignes.append([retour])
    return f"<b>{escape(titre)}</b>\n\nQuelle est ta question ?", K(lignes)


def liste_themes(themes: list[Theme]) -> tuple[str, K]:
    """« Autres sujets » : les thèmes de la note d'engagement (hors « Trouver un bureau »)."""
    lignes = [[B(f"{t.emoji or ''} {t.nom_fr}".strip(), callback_data=f"th:{t.code}")] for t in themes if t.code != "CAM"]
    lignes.append([RETOUR_MENU])
    return "<b>📚 Autres sujets</b>\n\nChoisis un thème :", K(lignes)


def liste_services(services: list[Service]) -> tuple[str, K]:
    lignes = [[B(s.nom, callback_data=f"sv:{s.code}")] for s in services]
    lignes.append([RETOUR_MENU])
    return "<b>📍 Trouver un bureau</b>\n\nQuel service cherches-tu ?", K(lignes)


# ---------------------------------------------------------------- fiches et services
def _ligne_validation(f: FicheQR) -> str:
    if f.statut == Statut.VALIDEE and f.valideur and f.date_validation:
        return f"✅ <i>Validé par {escape(f.valideur)} le {f.date_validation:%d/%m/%Y}</i>"
    return "⚠️ <i>Information de démonstration, pas encore validée par l'administration.</i>"


def carte_fiche(f: FicheQR) -> str:
    """Réponse complète (BF-03) : réponse, service, horaires, contact, mention de validation."""
    lignes = [f"<b>{escape(f.question_type)}</b>", "", escape(f.reponse_fr)]
    s = f.service
    if s:
        lignes += ["", f"🏢 <b>Service</b> : {escape(s.nom)}"]
        if s.horaires:
            lignes.append(f"🕒 <b>Horaires</b> : {escape(s.horaires)}")
        if s.contact:
            lignes.append(f"☎️ <b>Contact</b> : {escape(s.contact)}")
    lignes += ["", _ligne_validation(f)]
    return "\n".join(lignes)


def clavier_fiche(f: FicheQR, id_interaction: int, retour: B | None = None) -> K:
    lignes = []
    if f.service:
        lignes.append([B("📍 Où se trouve ce service ?", callback_data=f"sv:{f.service.code}")])
    lignes.append([B("👍 Utile", callback_data=f"av:{id_interaction}:1"),
                   B("👎 Pas utile", callback_data=f"av:{id_interaction}:-1")])
    lignes.append([retour, RETOUR_MENU] if retour else [RETOUR_MENU])
    return K(lignes)


def carte_service(s: Service) -> str:
    lignes = [f"<b>🏢 {escape(s.nom)}</b>"]
    if s.missions:
        lignes += ["", escape(s.missions)]
    lignes.append("")
    lieu = s.lieu
    if lieu and (lieu.batiment or lieu.bureau):
        morceaux = [x for x in (lieu.batiment and f"Bâtiment {lieu.batiment}", lieu.etage,
                                lieu.bureau and f"bureau {lieu.bureau}") if x]
        lignes.append(f"📍 <b>Emplacement</b> : {escape(', '.join(morceaux))}")
    else:
        lignes.append("📍 <b>Emplacement</b> : [à valider]")
    if s.horaires:
        lignes.append(f"🕒 <b>Horaires</b> : {escape(s.horaires)}")
    if s.contact:
        lignes.append(f"☎️ <b>Contact</b> : {escape(s.contact)}")
    lignes += ["", "<i>Le plan et l'itinéraire en photos arriveront avec la mini-app.</i>"]
    return "\n".join(lignes)


def clavier_retour_service() -> K:
    return K([[B("📍 Autres services", callback_data="ru:BUR"), RETOUR_MENU]])


def bouton_retour_rubrique(r: Rubrique) -> B:
    return B(f"⬅️ {r.libelle}", callback_data=f"ru:{r.code}")


# ---------------------------------------------------------------- textes fixes
AIDE = (
    "<b>Comment m'utiliser</b>\n\n"
    "• /start : le menu des démarches\n"
    "• /services : la liste des services et leur emplacement\n"
    "• /niveau : changer ton niveau\n"
    "• /contact : contacter l'école\n"
    "• /aide : ce message\n\n"
    "Chaque réponse indique le service compétent et si l'information a été validée par l'administration."
)

CONTACT = (
    "<b>☎️ Contacter l'ENSPD</b>\n\n"
    "École Nationale Supérieure Polytechnique de Douala\n"
    "BP 2701 Douala\n"
    "Tél. : +237 697 54 22 40\n"
    "E-mail : contact@enspd-udo.cm"
)

TEXTE_LIBRE = (
    "Je ne comprends pas encore les questions écrites librement : cette fonction arrive "
    "dans la prochaine version. Ta question a été enregistrée pour enrichir la base.\n\n"
    "En attendant, choisis une démarche :"
)
