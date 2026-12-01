"""
Textes et claviers du bot (fonctions pures, testées sans Telegram).

Format des callback_data (64 octets max imposés par Telegram) :
  menu                 retour au menu
  th:<CODE_THEME>      liste des fiches d'un thème
  fi:<CODE_FICHE>      affiche une fiche
  sv:<CODE_SERVICE>    affiche un service
  av:<id_interaction>:<1|-1>   avis utile / pas utile
"""
from html import escape

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K

from core.models import FicheQR, Service, Statut, Theme

AVERTISSEMENT_DEMO = "⚠️ <i>Version de démonstration : informations pas encore validées par l'administration.</i>"


def accueil(prenom: str | None, mode_demo: bool) -> str:
    salut = f"Bonjour {escape(prenom)} 👋" if prenom else "Bonjour 👋"
    lignes = [
        f"<b>{salut}</b>",
        "Je suis <b>ENSPD Assistant</b>, l'assistant d'orientation des étudiants de "
        "l'École Nationale Supérieure Polytechnique de Douala.",
        "",
        "Choisis un thème :",
    ]
    if mode_demo:
        lignes += ["", AVERTISSEMENT_DEMO]
    return "\n".join(lignes)


def clavier_menu(themes: list[Theme]) -> K:
    boutons = [B(f"{t.emoji or ''} {t.nom_fr}".strip(), callback_data=f"th:{t.code}") for t in themes]
    lignes = [boutons[i:i + 2] for i in range(0, len(boutons), 2)]   # 2 boutons par ligne
    return K(lignes)


def liste_fiches(theme: Theme, fiches: list[FicheQR]) -> tuple[str, K]:
    titre = f"<b>{theme.emoji or ''} {escape(theme.nom_fr)}</b>"
    if not fiches:
        return (f"{titre}\n\nAucune information disponible pour ce thème pour le moment.",
                K([[B("⬅️ Menu", callback_data="menu")]]))
    lignes = [[B(f.question_type, callback_data=f"fi:{f.code}")] for f in fiches]
    lignes.append([B("⬅️ Menu", callback_data="menu")])
    return f"{titre}\n\nQuelle est ta question ?", K(lignes)


def liste_services(services: list[Service]) -> tuple[str, K]:
    lignes = [[B(s.nom, callback_data=f"sv:{s.code}")] for s in services]
    lignes.append([B("⬅️ Menu", callback_data="menu")])
    return "<b>📍 Trouver un bureau</b>\n\nQuel service cherches-tu ?", K(lignes)


def _ligne_validation(f: FicheQR) -> str:
    if f.statut == Statut.VALIDEE and f.valideur and f.date_validation:
        return f"✅ <i>Validé par {escape(f.valideur)} le {f.date_validation:%d/%m/%Y}</i>"
    return "⚠️ <i>Information de démonstration, pas encore validée par l'administration.</i>"


def carte_fiche(f: FicheQR) -> str:
    """Réponse complète (BF-03) : réponse, service, horaires, contact, mention de validation."""
    lignes = [f"<b>{f.theme.emoji or ''} {escape(f.question_type)}</b>", "", escape(f.reponse_fr)]
    s = f.service
    if s:
        lignes += ["", f"🏢 <b>Service</b> : {escape(s.nom)}"]
        if s.horaires:
            lignes.append(f"🕒 <b>Horaires</b> : {escape(s.horaires)}")
        if s.contact:
            lignes.append(f"☎️ <b>Contact</b> : {escape(s.contact)}")
    lignes += ["", _ligne_validation(f)]
    return "\n".join(lignes)


def clavier_fiche(f: FicheQR, id_interaction: int) -> K:
    lignes = []
    if f.service:
        lignes.append([B("📍 Où se trouve ce service ?", callback_data=f"sv:{f.service.code}")])
    lignes.append([B("👍 Utile", callback_data=f"av:{id_interaction}:1"),
                   B("👎 Pas utile", callback_data=f"av:{id_interaction}:-1")])
    lignes.append([B(f"⬅️ {f.theme.nom_fr}", callback_data=f"th:{f.theme.code}"), B("🏠 Menu", callback_data="menu")])
    return K(lignes)


def carte_service(s: Service) -> str:
    lignes = [f"<b>🏢 {escape(s.nom)}</b>"]
    if s.missions:
        lignes += ["", escape(s.missions)]
    lignes.append("")
    lieu = s.lieu
    if lieu and (lieu.batiment or lieu.bureau):
        morceaux = [x for x in (lieu.batiment and f"Bâtiment {lieu.batiment}", lieu.etage, lieu.bureau and f"bureau {lieu.bureau}") if x]
        lignes.append(f"📍 <b>Emplacement</b> : {escape(', '.join(morceaux))}")
    else:
        lignes.append("📍 <b>Emplacement</b> : [à valider]")
    if s.horaires:
        lignes.append(f"🕒 <b>Horaires</b> : {escape(s.horaires)}")
    if s.contact:
        lignes.append(f"☎️ <b>Contact</b> : {escape(s.contact)}")
    lignes += ["", "<i>Le plan et l'itinéraire en photos arriveront avec la mini-app.</i>"]
    return "\n".join(lignes)


def clavier_retour() -> K:
    return K([[B("📍 Autres services", callback_data="th:CAM"), B("🏠 Menu", callback_data="menu")]])


AIDE = (
    "<b>Comment m'utiliser</b>\n\n"
    "• /start : le menu des thèmes\n"
    "• /services : la liste des services et leur emplacement\n"
    "• /contact : contacter l'école\n"
    "• /aide : ce message\n\n"
    "Touche un thème, puis ta question. Chaque réponse indique le service compétent "
    "et si l'information a été validée par l'administration."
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
    "En attendant, choisis un thème :"
)
