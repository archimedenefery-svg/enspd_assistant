"""
Bot Telegram ENSPD Assistant — version 1 (à faire valider par l'administration).

Lancer :  python -m bot.main      (arrêt : Ctrl+C)
Un seul programme à la fois peut utiliser un token : ne pas lancer le bot sur deux PC.
"""
import hashlib
import html
import logging
import re
from pathlib import Path

from telegram import BotCommand, InlineKeyboardButton as B, Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from bot import vues
from bot.menu import charger as charger_menu
from core import depot
from core.config import BOT_TOKEN, HASH_SEL, MODE_DEMO
from core.db import init_db, session_scope
from core.models import Interaction

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s : %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)   # évite d'afficher le token dans les logs
log = logging.getLogger("enspd")

HTML = ParseMode.HTML
BANNIERE = Path(__file__).resolve().parent / "assets" / "banniere.jpg"
LIMITE_LEGENDE = 1024          # Telegram : longueur maximale de la légende d'une photo
NIVEAU_PASSE = "-"             # l'utilisateur a choisi « Passer »
MENU = charger_menu()
EFFET_CONFETTIS = "5046509860389126442"   # effet animé 🎉 de Telegram (conversations privées)


def anonyme(user_id: int) -> str:
    """Identifiant Telegram haché avec un sel : on peut compter les utilisateurs sans les identifier."""
    return hashlib.sha256(f"{HASH_SEL}:{user_id}".encode()).hexdigest()


def enregistrer(user_id: int, question: str, fiche_id: int | None = None) -> int:
    with session_scope() as s:
        i = Interaction(utilisateur_hash=anonyme(user_id), question=question[:1000], fiche_id=fiche_id)
        s.add(i)
        s.flush()
        return i.id


def libelle_niveau(code: str | None) -> str | None:
    return MENU.niveaux.get(code) if code and code != NIVEAU_PASSE else None


def longueur_visible(texte_html: str) -> int:
    return len(html.unescape(re.sub(r"<[^>]+>", "", texte_html)))


# ---------------------------------------------------------------- envoi
async def envoyer_banniere(update: Update, ctx: ContextTypes.DEFAULT_TYPE, texte: str, clavier) -> None:
    """Message d'accueil : bannière + texte + boutons. L'identifiant de la photo est mémorisé
    après le premier envoi pour ne pas la renvoyer à chaque /start."""
    photo = ctx.bot_data.get("banniere_id") or BANNIERE.read_bytes()
    msg = await update.effective_chat.send_photo(photo, caption=texte, parse_mode=HTML, reply_markup=clavier)
    ctx.bot_data["banniere_id"] = msg.photo[-1].file_id


async def afficher(q, texte: str, clavier) -> None:
    """Remplace le contenu du message touché. Sous la bannière, on modifie la légende tant
    qu'elle tient dans la limite de Telegram ; sinon on envoie un nouveau message."""
    try:
        if q.message.photo:
            if longueur_visible(texte) <= LIMITE_LEGENDE:
                await q.edit_message_caption(caption=texte, parse_mode=HTML, reply_markup=clavier)
            else:
                await q.message.reply_text(texte, parse_mode=HTML, reply_markup=clavier)
        else:
            await q.edit_message_text(texte, parse_mode=HTML, reply_markup=clavier)
    except BadRequest as e:
        if "not modified" not in str(e).lower():   # double appui sur le même bouton : sans effet
            raise


# ---------------------------------------------------------------- commandes
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_chat.send_action(ChatAction.TYPING)
    prenom = update.effective_user.first_name
    with session_scope() as s:
        p = depot.profil(s, anonyme(update.effective_user.id))
        niveau = p.niveau if p else None
    if p is None and MENU.niveaux:                       # premier passage : on demande le niveau
        await envoyer_banniere(update, ctx, vues.question_niveau(prenom, True), vues.clavier_niveaux(MENU))
    else:
        await envoyer_banniere(update, ctx, vues.accueil(prenom, MODE_DEMO, libelle_niveau(niveau)),
                               vues.clavier_menu(MENU))


async def cmd_niveau(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(vues.question_niveau(None, False), parse_mode=HTML,
                                    reply_markup=vues.clavier_niveaux(MENU))


async def cmd_aide(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(vues.AIDE, parse_mode=HTML)


async def cmd_contact(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(vues.CONTACT, parse_mode=HTML, reply_markup=vues.clavier_contact())


async def cmd_services(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    with session_scope() as s:
        texte, clavier = vues.liste_services(depot.services(s))
    await update.message.reply_text(texte, parse_mode=HTML, reply_markup=clavier)


# ---------------------------------------------------------------- boutons
def ecran_rubrique(s, code: str, prenom: str | None, uid: int):
    """Contenu à afficher quand on touche une rubrique du menu d'accueil."""
    r = MENU.rubrique(code)
    if r is None:
        return None
    if r.action == "services":
        return vues.liste_services(depot.services(s))
    if r.action == "themes":
        return vues.liste_themes(depot.themes(s))
    if r.action == "profil":
        return vues.question_niveau(prenom, False), vues.clavier_niveaux(MENU)
    if r.action == "parcours":
        p = depot.profil(s, anonyme(uid))
        return vues.ecran_parcours_choix(MENU, p.etape if p else None)
    fiches = depot.fiches_par_codes(s, r.fiches, MODE_DEMO)
    if len(fiches) == 1:                                 # une seule fiche : on l'affiche directement
        f = fiches[0]
        id_inter = enregistrer(uid, f"[menu] {f.question_type}", f.id)
        return vues.carte_fiche(f), vues.clavier_fiche(f, id_inter, liens=MENU.liens)
    return vues.liste_fiches(r.bouton, fiches, origine=f"r{r.code}")


def bouton_retour(origine: str) -> B | None:
    if origine.startswith("r") and (r := MENU.rubrique(origine[1:])):
        return vues.bouton_retour_rubrique(r)
    if origine.startswith("t"):
        return B("⬅️ Autres sujets", callback_data="ru:AUT")
    return None


async def boutons(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    data = q.data or ""
    uid = update.effective_user.id
    prenom = update.effective_user.first_name

    if data.startswith("av:"):                                   # avis utile / pas utile (BF-07)
        _, id_inter, valeur = data.split(":")
        with session_scope() as s:
            inter = s.get(Interaction, int(id_inter))
            if inter and inter.utilisateur_hash == anonyme(uid):
                inter.avis = int(valeur)
        await q.answer("Merci pour ton avis 🙏")
        return

    await q.answer()
    ecran, fini = None, False
    with session_scope() as s:
        if data == "menu":
            p = depot.profil(s, anonyme(uid))
            ecran = vues.accueil(prenom, MODE_DEMO, libelle_niveau(p.niveau if p else None)), vues.clavier_menu(MENU)
        elif data.startswith("ni:"):
            code = data[3:]
            if code == NIVEAU_PASSE or code in MENU.niveaux:
                depot.enregistrer_profil(s, anonyme(uid), niveau=code)
                ecran = vues.accueil(prenom, MODE_DEMO, libelle_niveau(code)), vues.clavier_menu(MENU)
        elif data.startswith("ru:"):
            ecran = ecran_rubrique(s, data[3:], prenom, uid)
        elif data.startswith("th:"):
            code = data[3:]
            theme = next((t for t in depot.themes(s) if t.code == code), None)
            if theme:
                titre = f"{theme.emoji or ''} {theme.nom_fr}".strip()
                ecran = vues.liste_fiches(titre, depot.fiches_du_theme(s, code, MODE_DEMO),
                                          retour=B("⬅️ Autres sujets", callback_data="ru:AUT"), origine=f"t{code}")
        elif data.startswith("sv:"):
            service = depot.service_par_code(s, data[3:])
            if service:
                ecran = vues.carte_service(service), vues.clavier_service(service)
        elif data.startswith("fi:"):
            _, code, *reste = data.split(":")
            fiche = depot.fiche_par_code(s, code, MODE_DEMO)
            if fiche is None:                                    # fiche dépubliée entre-temps
                ecran = "Cette information n'est plus disponible.", vues.clavier_menu(MENU)
            else:
                id_inter = enregistrer(uid, f"[menu] {fiche.question_type}", fiche.id)
                ecran = vues.carte_fiche(fiche), vues.clavier_fiche(
                    fiche, id_inter, bouton_retour(reste[0] if reste else ""), MENU.liens)
        elif data.startswith("pa"):
            ecran, fini = ecran_parcours(s, data, uid)
        elif data.startswith("lo:"):
            service = depot.service_par_code(s, data[3:])
            if service and service.lieu and service.lieu.latitude is not None:
                lieu = service.lieu
                adresse = ", ".join(x for x in (lieu.batiment and f"Bâtiment {lieu.batiment}", lieu.etage, lieu.bureau) if x)
                await q.message.reply_venue(lieu.latitude, lieu.longitude, title=service.nom, address=adresse or "ENSPD")

    if ecran:
        await afficher(q, *ecran)
    if fini:                                                     # fin du parcours : message avec confettis
        try:
            await q.message.reply_text("🎉", message_effect_id=EFFET_CONFETTIS)
        except BadRequest:
            pass


def ecran_parcours(s, data: str, uid: int):
    """pa / pa:liste → choix de l'étape ; pa:<n> → étape n ; pa:ok:<n> → étape n faite.
    Renvoie (écran, parcours_terminé)."""
    total = len(MENU.parcours)
    h = anonyme(uid)
    morceaux = data.split(":")
    if len(morceaux) == 3 and morceaux[1] == "ok" and morceaux[2].isdigit():
        n = int(morceaux[2])
        depot.enregistrer_profil(s, h, etape=n)
        if n >= total:
            return vues.ecran_fin(depot.fiche_par_code(s, MENU.fin_parcours, MODE_DEMO), total), True
        n += 1
    elif len(morceaux) == 2 and morceaux[1].isdigit():
        n = int(morceaux[1])
    else:
        p = depot.profil(s, h)
        return vues.ecran_parcours_choix(MENU, p.etape if p else None), False
    n = min(max(n, 1), total)
    fiche = depot.fiche_par_code(s, MENU.parcours[n - 1].fiche, MODE_DEMO)
    return vues.ecran_etape(MENU, n, fiche), False


# ---------------------------------------------------------------- texte libre
async def texte_libre(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """V1 : la question est enregistrée « sans réponse » (BF-05, BF-16). La compréhension arrive à l'étape 3."""
    await update.effective_chat.send_action(ChatAction.TYPING)
    enregistrer(update.effective_user.id, update.message.text)
    await update.message.reply_text(vues.TEXTE_LIBRE, parse_mode=HTML, reply_markup=vues.clavier_menu(MENU))


async def erreur(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    log.exception("Erreur pendant le traitement d'un message", exc_info=ctx.error)


async def au_demarrage(app: Application) -> None:
    await app.bot.set_my_commands([
        BotCommand("start", "Menu des démarches"),
        BotCommand("services", "Services et emplacements"),
        BotCommand("niveau", "Changer mon niveau"),
        BotCommand("contact", "Contacter l'école"),
        BotCommand("aide", "Comment utiliser le bot"),
    ])
    moi = await app.bot.get_me()
    log.info("Bot @%s démarré (mode démo : %s). Ctrl+C pour arrêter.", moi.username, "oui" if MODE_DEMO else "non")


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN vide : ouvre le fichier .env et colle le token donné par @BotFather.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(au_demarrage).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("niveau", cmd_niveau))
    app.add_handler(CommandHandler("aide", cmd_aide))
    app.add_handler(CommandHandler("contact", cmd_contact))
    app.add_handler(CommandHandler("services", cmd_services))
    app.add_handler(CallbackQueryHandler(boutons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texte_libre))
    app.add_error_handler(erreur)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
