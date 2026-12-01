"""
Bot Telegram ENSPD Assistant — étape 2 : menu, fiches, services, avis.

Lancer :  python -m bot.main      (arrêt : Ctrl+C)
Un seul programme à la fois peut utiliser un token : ne pas lancer le bot sur deux PC.
"""
import hashlib
import logging

from telegram import BotCommand, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from bot import vues
from core import depot
from core.config import BOT_TOKEN, HASH_SEL, MODE_DEMO
from core.db import init_db, session_scope
from core.models import Interaction

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s : %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)   # évite d'afficher le token dans les logs
log = logging.getLogger("enspd")

HTML = ParseMode.HTML


def anonyme(user_id: int) -> str:
    """Identifiant Telegram haché avec un sel : on peut compter les utilisateurs sans les identifier."""
    return hashlib.sha256(f"{HASH_SEL}:{user_id}".encode()).hexdigest()


def enregistrer(user_id: int, question: str, fiche_id: int | None = None) -> int:
    with session_scope() as s:
        i = Interaction(utilisateur_hash=anonyme(user_id), question=question[:1000], fiche_id=fiche_id)
        s.add(i)
        s.flush()
        return i.id


# ---------------------------------------------------------------- commandes
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    with session_scope() as s:
        clavier = vues.clavier_menu(depot.themes(s))
    await update.message.reply_text(vues.accueil(update.effective_user.first_name, MODE_DEMO),
                                    parse_mode=HTML, reply_markup=clavier)


async def cmd_aide(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(vues.AIDE, parse_mode=HTML)


async def cmd_contact(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(vues.CONTACT, parse_mode=HTML)


async def cmd_services(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    with session_scope() as s:
        texte, clavier = vues.liste_services(depot.services(s))
    await update.message.reply_text(texte, parse_mode=HTML, reply_markup=clavier)


# ---------------------------------------------------------------- boutons
async def boutons(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    data = q.data or ""
    uid = update.effective_user.id

    if data.startswith("av:"):                                   # avis utile / pas utile (BF-07)
        _, id_inter, valeur = data.split(":")
        with session_scope() as s:
            inter = s.get(Interaction, int(id_inter))
            if inter and inter.utilisateur_hash == anonyme(uid):
                inter.avis = int(valeur)
        await q.answer("Merci pour ton avis 🙏")
        return

    await q.answer()

    with session_scope() as s:
        if data == "menu":
            texte, clavier = vues.accueil(update.effective_user.first_name, MODE_DEMO), vues.clavier_menu(depot.themes(s))
        elif data == "th:CAM":
            texte, clavier = vues.liste_services(depot.services(s))
        elif data.startswith("th:"):
            code = data[3:]
            theme = next((t for t in depot.themes(s) if t.code == code), None)
            if theme is None:
                return
            texte, clavier = vues.liste_fiches(theme, depot.fiches_du_theme(s, code, MODE_DEMO))
        elif data.startswith("sv:"):
            service = depot.service_par_code(s, data[3:])
            if service is None:
                return
            texte, clavier = vues.carte_service(service), vues.clavier_retour()
        elif data.startswith("fi:"):
            fiche = depot.fiche_par_code(s, data[3:], MODE_DEMO)
            if fiche is None:                                    # fiche dépubliée entre-temps
                texte, clavier = "Cette information n'est plus disponible.", vues.clavier_menu(depot.themes(s))
            else:
                id_inter = enregistrer(uid, f"[menu] {fiche.question_type}", fiche.id)
                texte, clavier = vues.carte_fiche(fiche), vues.clavier_fiche(fiche, id_inter)
        else:
            return

    await q.edit_message_text(texte, parse_mode=HTML, reply_markup=clavier)


# ---------------------------------------------------------------- texte libre
async def texte_libre(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Étape 2 : la question est enregistrée « sans réponse » (BF-05, BF-16). Le NLP arrive à l'étape 3."""
    enregistrer(update.effective_user.id, update.message.text)
    with session_scope() as s:
        clavier = vues.clavier_menu(depot.themes(s))
    await update.message.reply_text(vues.TEXTE_LIBRE, parse_mode=HTML, reply_markup=clavier)


async def erreur(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    log.exception("Erreur pendant le traitement d'un message", exc_info=ctx.error)


async def au_demarrage(app: Application) -> None:
    await app.bot.set_my_commands([
        BotCommand("start", "Menu des thèmes"),
        BotCommand("services", "Services et emplacements"),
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
    app.add_handler(CommandHandler("aide", cmd_aide))
    app.add_handler(CommandHandler("contact", cmd_contact))
    app.add_handler(CommandHandler("services", cmd_services))
    app.add_handler(CallbackQueryHandler(boutons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texte_libre))
    app.add_error_handler(erreur)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
