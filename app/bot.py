"""Bot Telegram MediSafe AI (lot E). Lancer : python -m app.bot

Aucune logique médicale ici : le bot affiche ce que décident le moteur et le filtre.

Version minimale : consentement, saisie d'un nom, confirmation, réponse.
À DÉVELOPPER (dossier, 5.3 et 5.7) : les commandes qui appellent a_developper(), la photo,
les textes, la gestion des erreurs et le découpage des longs messages.
"""
import logging
import os

from dotenv import load_dotenv
from telegram import InlineKeyboardButton as Bouton
from telegram import InlineKeyboardMarkup as Clavier
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from app import conformite, messages
from app.base import Base
from app.identification import identifier
from app.profils import Profils, pseudonyme
from app.service import reponse

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)   # ses journaux affichent le jeton du bot
base, profils = Base(), Profils()

ACCUEIL = ("Bienvenue sur MediSafe AI (prototype en développement). Votre accord est gardé "
           "en mémoire jusqu'à l'arrêt du bot. Les échanges Telegram ne sont pas chiffrés de "
           "bout en bout : n'indiquez ni votre nom ni votre numéro.\n\n"
           + messages.AVERTISSEMENT)
AIDE = "Envoyez le nom d'un produit pour le vérifier."


def pid(update):
    return pseudonyme(update.effective_user.id)


async def exiger_profil(update):
    p = profils.lire(pid(update))
    if p is None:
        await update.effective_message.reply_text("Tapez d'abord /start pour donner votre accord.")
    return p


async def a_developper(update):
    await update.message.reply_text("Cette fonction n'est pas encore disponible.")


async def start(update, ctx):
    await update.message.reply_text(ACCUEIL, reply_markup=Clavier([[
        Bouton("J'accepte", callback_data="ok"), Bouton("Je refuse", callback_data="non")]]))


async def aide(update, ctx):
    await update.message.reply_text(AIDE)


async def ajouter(update, ctx):
    """/ajouter <nom> : proposer les candidats en boutons, puis ajouter le traitement."""
    await a_developper(update)


async def retirer(update, ctx):
    """/retirer <nom> : retirer un traitement."""
    await a_developper(update)


async def allergie(update, ctx):
    """/allergie <nom> : enregistrer les clés données par profils.reconnaitre_allergie.

    Si le nom est inconnu, ne rien enregistrer et répondre « Allergie NON enregistrée ».
    """
    await a_developper(update)


async def situation(update, ctx):
    """/situation grossesse|allaitement|reins|enfant oui|non : remplir « conditions »."""
    await a_developper(update)


async def profil(update, ctx):
    """/profil : afficher traitements, allergies et situations."""
    await a_developper(update)


async def supprimer(update, ctx):
    """/supprimer : effacer immédiatement toutes les données de l'utilisateur."""
    await a_developper(update)


async def photo(update, ctx):
    """Photo de boîte : app.photo.lire_nom, puis identification et confirmation."""
    await a_developper(update)


async def texte(update, ctx):
    if await exiger_profil(update) is None:
        return
    message = update.message.text
    if conformite.est_demande_interdite(message):
        await update.message.reply_text(messages.REFUS_PRESCRIPTION)
        return
    candidats = identifier(message, base)
    if not candidats:
        await update.message.reply_text(messages.REFUS_INCONNU)
        return
    await update.message.reply_text("Est-ce bien ce produit ?", reply_markup=Clavier(
        [[Bouton(c["nom"], callback_data=f"verif:{c['id']}")] for c in candidats]))


async def bouton(update, ctx):
    q = update.callback_query
    await q.answer()
    if q.data == "ok":
        profils.creer(pid(update))
        await q.edit_message_text("Merci ! " + AIDE)
    elif q.data == "non":
        await q.edit_message_text("Compris : aucune donnée n'est enregistrée.")
    elif (p := profils.lire(pid(update))) is None:
        await q.edit_message_text("Tapez d'abord /start.")
    elif q.data.startswith("verif:"):
        await q.message.reply_text(reponse(p, base.produits[q.data[6:]], base))


def main():
    load_dotenv()
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    for f in (start, aide, ajouter, retirer, allergie, situation, profil, supprimer):
        app.add_handler(CommandHandler(f.__name__, f))
    app.add_handler(CallbackQueryHandler(bouton))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texte))
    app.run_polling()


if __name__ == "__main__":
    main()
