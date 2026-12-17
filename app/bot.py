"""Bot Telegram MediSafe AI (prototype). Lancer : python -m app.bot

Aucune logique médicale ici : le bot affiche ce que décident le moteur et le filtre.
"""
import logging
import os

from dotenv import load_dotenv
from telegram import InlineKeyboardButton as Bouton
from telegram import InlineKeyboardMarkup as Clavier
from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app import conformite, messages
from app.base import Base
from app.identification import identifier
from app.photo import lire_nom
from app.profils import Profils, pseudonyme
from app.service import reponse

logging.basicConfig(level=logging.INFO)
base, profils = Base(), Profils()

ACCUEIL = ("Bienvenue sur MediSafe AI (prototype). Je vérifie si un médicament, un complément "
           "ou une plante présente un risque avec vos traitements.\n\nPour cela, j'enregistre "
           "vos traitements. Vous pouvez tout effacer à tout moment avec /supprimer. Les "
           "échanges Telegram ne sont pas chiffrés de bout en bout : n'indiquez ni votre nom "
           "ni votre numéro.\n\n" + messages.AVERTISSEMENT)
AIDE = ("Envoyez le nom d'un produit, ou une photo nette de sa boîte, pour le vérifier.\n"
        "/ajouter <nom> : ajouter un traitement suivi\n/retirer <nom> : retirer un traitement\n"
        "/allergie <nom> : déclarer une allergie (ex. penicillines)\n"
        "/situation grossesse|allaitement|reins|enfant oui|non\n/profil : voir mon profil\n/supprimer : effacer mes données")


def pid(update):
    return pseudonyme(update.effective_user.id)


async def exiger_profil(update):
    p = profils.lire(pid(update))
    if p is None:
        await update.effective_message.reply_text("Tapez d'abord /start pour donner votre accord.")
    return p


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ACCUEIL, reply_markup=Clavier([[
        Bouton("J'accepte", callback_data="ok"), Bouton("Je refuse", callback_data="non")]]))


async def aide(update: Update, ctx):
    await update.message.reply_text(AIDE)


async def ajouter(update: Update, ctx):
    if await exiger_profil(update) is None:
        return
    candidats = identifier(" ".join(ctx.args), base)
    if not candidats:
        await update.message.reply_text(messages.REFUS_INCONNU)
        return
    await update.message.reply_text("Quel produit prenez-vous ?", reply_markup=Clavier(
        [[Bouton(c["nom"], callback_data=f"ajout:{c['id']}")] for c in candidats]))


async def retirer(update: Update, ctx):
    if (p := await exiger_profil(update)) is None:
        return
    candidats = {c["id"] for c in identifier(" ".join(ctx.args), base)}
    profils.modifier(pid(update), "traitements", [t for t in p["traitements"]
                                                  if t not in candidats])
    await update.message.reply_text("C'est noté.")


async def allergie(update: Update, ctx):
    if (p := await exiger_profil(update)) is None:
        return
    profils.modifier(pid(update), "allergies", p["allergies"] + [" ".join(ctx.args).lower()])
    await update.message.reply_text("Allergie enregistrée.")


SITUATIONS = {"grossesse": "GROSSESSE", "allaitement": "ALLAITEMENT",
              "reins": "INSUFFISANCE_RENALE", "enfant": "MOINS_DE_15_ANS"}


async def situation(update: Update, ctx):
    if (p := await exiger_profil(update)) is None:
        return
    args = [a.lower() for a in ctx.args] + ["", ""]
    if args[0] not in SITUATIONS or args[1] not in ("oui", "non"):
        await update.message.reply_text("Exemple : /situation grossesse non")
        return
    conditions = {**p.get("conditions", {}), SITUATIONS[args[0]]: args[1] == "oui"}
    profils.modifier(pid(update), "conditions", conditions)
    await update.message.reply_text("C'est noté.")


async def profil(update: Update, ctx):
    if (p := await exiger_profil(update)) is None:
        return
    noms = [base.produits[t]["nom"] for t in p["traitements"]] or ["aucun"]
    etats = {True: "oui", False: "non", None: "non renseigné"}
    situ = ", ".join(f"{k} : {etats[p.get('conditions', {}).get(c)]}"
                     for k, c in SITUATIONS.items())
    await update.message.reply_text(
        f"Traitements : {', '.join(noms)}\nAllergies : {', '.join(p['allergies']) or 'aucune'}"
        f"\nSituation : {situ}")


async def supprimer(update: Update, ctx):
    profils.supprimer(pid(update))
    await update.message.reply_text("Toutes vos données ont été effacées.")


async def texte(update: Update, ctx):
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


async def photo(update: Update, ctx):
    if await exiger_profil(update) is None:
        return
    await update.message.chat.send_action("typing")
    fichier = await update.message.photo[-1].get_file()          # plus grande taille
    nom = lire_nom(bytes(await fichier.download_as_bytearray()))  # en mémoire seulement
    candidats = identifier(nom, base) if nom else []
    if not candidats:
        await update.message.reply_text(messages.REFUS_PHOTO)
        return
    await update.message.reply_text(f"J'ai lu « {nom} ». Est-ce bien ce produit ?",
                                    reply_markup=Clavier([[Bouton(c["nom"],
                                    callback_data=f"verif:{c['id']}")] for c in candidats]))


async def bouton(update: Update, ctx):
    q = update.callback_query
    await q.answer()
    if q.data == "ok":
        profils.creer(pid(update))
        await q.edit_message_text("Merci ! Ajoutez vos traitements avec /ajouter, puis "
                                  "envoyez le nom d'un produit à vérifier.\n\n" + AIDE)
    elif q.data == "non":
        await q.edit_message_text("Compris : aucune donnée n'est enregistrée.")
    elif (p := profils.lire(pid(update))) is None:
        await q.edit_message_text("Tapez d'abord /start.")
    elif q.data.startswith("ajout:"):
        profils.modifier(pid(update), "traitements",
                         sorted(set(p["traitements"]) | {q.data[6:]}))
        await q.edit_message_text(f"Ajouté : {base.produits[q.data[6:]]['nom']}")
    elif q.data.startswith("verif:"):
        await q.edit_message_text("Analyse en cours…")
        await q.message.reply_text(reponse(p, base.produits[q.data[6:]], base))


def main():
    load_dotenv()
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    for nom, f in [("start", start), ("aide", aide), ("ajouter", ajouter), ("retirer", retirer),
                   ("allergie", allergie), ("situation", situation), ("profil", profil),
                   ("supprimer", supprimer)]:
        app.add_handler(CommandHandler(nom, f))
    app.add_handler(CallbackQueryHandler(bouton))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texte))
    app.run_polling()


if __name__ == "__main__":
    main()
