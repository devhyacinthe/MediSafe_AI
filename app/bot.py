"""Bot Telegram MediSafe AI (lot E). Lancer : python -m app.bot

Aucune logique médicale ici : le bot affiche ce que décident le moteur et le filtre.
Rien n'est enregistré avant « J'accepte » ; /supprimer efface tout, immédiatement.
"""
import asyncio
import logging
import os

from dotenv import load_dotenv
from telegram import BotCommand
from telegram import InlineKeyboardButton as Bouton
from telegram import InlineKeyboardMarkup as Clavier
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from app import conformite, contrats, messages, moteur
from app.base import Base
from app.identification import identifier, identifier_saisie, normaliser, trouver_produits
from app.photo import lire_medicaments
from app.profils import Profils, pseudonyme, reconnaitre_allergie
from app.service import rapport, reponse

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)   # ses journaux affichent le jeton du bot
log = logging.getLogger("medisafe")
load_dotenv()                                           # avant Profils() : lit MONGODB_PROFILS_URI
base, profils = Base(), Profils()

LIMITE = 4096                                           # taille maximale d'un message Telegram
RAPPEL_ECRITURE = 4                                     # s ; Telegram efface « écrit… » après 5 s
MAX_PRODUITS = 5                                        # vérifiés ensemble (lisibilité, 64 octets)
ATTENTE_ALBUM = 2.0                                     # s : Telegram envoie un album photo par photo
ACCUEIL = ("👋 Bienvenue sur MediSafe AI (prototype en développement).\n\n"
           "Je vérifie si un médicament, une plante ou un complément présente un risque "
           "avec vos traitements, vos allergies et votre situation.\n\n"
           "🔒 Vos données :\n"
           "• enregistrées sous un pseudonyme, sans votre identifiant Telegram ;\n"
           "• effacées tout de suite avec /supprimer ;\n"
           "• les échanges Telegram ne sont pas chiffrés de bout en bout : n'indiquez ni "
           "votre nom ni votre numéro.\n\n"
           + messages.AVERTISSEMENT + "\n\nAcceptez-vous ces conditions ?")
SITUATIONS = {"grossesse": "GROSSESSE", "allaitement": "ALLAITEMENT",
              "reins": "INSUFFISANCE_RENALE", "enfant": "MOINS_DE_15_ANS"}
LIBELLE_SITUATION = {"GROSSESSE": "grossesse", "ALLAITEMENT": "allaitement",
                     "INSUFFISANCE_RENALE": "maladie des reins", "MOINS_DE_15_ANS": "enfant de moins de 15 ans"}
MENU = [("1. 👤 Mon profil", "menu:profil"), ("2. 💊 Ajouter un traitement", "menu:ajouter"),
        ("3. ➖ Retirer un traitement", "menu:retirer"), ("4. ⚠️ Déclarer une allergie", "menu:allergie"),
        ("5. 🩺 Ma situation", "menu:situation"), ("6. ❓ Aide", "menu:aide"),
        ("7. 🗑 Supprimer mes données", "menu:supprimer")]
# Telegram exige un texte avec les boutons : une seule ligne, les boutons font le reste.
# Les numéros des boutons restent utilisables au clavier (taper « 2 »).
TEXTE_MENU = "📋 Que voulez-vous faire ? (ou envoyez le nom d'un produit à vérifier)"
AIDE = ("❓ Aide MediSafe\n\n"
        "🔎 Vérifier un produit : envoyez son nom (ex. doliprane) ou une photo de la boîte "
        "(cadrez bien le nom du produit).\n"
        f"🔗 Vérifier plusieurs produits ensemble et entre eux (jusqu'à {MAX_PRODUITS}) : "
        "envoyez leurs noms dans un même message (ex. advil et kardegic), ou une photo "
        "(ou un album) avec plusieurs boîtes.\n\n"
        "📝 Compléter votre profil, pour une vérification plus juste :\n"
        "/ajouter <nom> : ajouter un traitement suivi (plusieurs : /ajouter coumadine et glucophage)\n"
        "/retirer <nom> : retirer un traitement\n"
        "/allergie <nom> : déclarer une allergie (substance ou famille, ex. penicillines)\n"
        "/situation grossesse|allaitement|reins|enfant oui|non\n\n"
        "👤 Vos données :\n"
        "/profil : voir votre profil\n"
        "/supprimer : effacer toutes vos données\n"
        "/menu : le menu numéroté\n\n"
        + messages.LEGENDE)


# ---------- utilitaires ----------

def decouper(texte, limite=LIMITE):
    """Découpe un long message en morceaux, de préférence aux sauts de ligne."""
    morceaux = []
    while len(texte) > limite:
        coupe = texte.rfind("\n", 0, limite)
        if coupe <= 0:
            coupe = limite
        morceaux.append(texte[:coupe])
        texte = texte[coupe:].lstrip("\n")
    if texte:
        morceaux.append(texte)
    return morceaux


async def envoyer(update, texte, clavier=None):
    morceaux = decouper(texte)
    for i, morceau in enumerate(morceaux):
        if clavier is not None and i == len(morceaux) - 1:
            await update.effective_message.reply_text(morceau, reply_markup=clavier)
        else:
            await update.effective_message.reply_text(morceau)


async def en_ecrivant(update, fonction, *args):
    """Exécute une fonction lente (LLM, vision, Atlas) hors de la boucle du bot, en affichant
    « MediSafe écrit… » tout du long : Telegram efface l'indicateur au bout de 5 s, il est
    donc renvoyé toutes les RAPPEL_ECRITURE secondes jusqu'à la fin."""
    tache = asyncio.ensure_future(asyncio.to_thread(fonction, *args))
    chat = getattr(update, "effective_chat", None)
    while chat is not None and not tache.done():
        try:
            await chat.send_action("typing")
        except Exception:                                  # l'indicateur n'est qu'un confort
            break
        await asyncio.wait([tache], timeout=RAPPEL_ECRITURE)
    return await tache


def boutons(lignes):
    return Clavier([[Bouton(texte, callback_data=donnee)] for texte, donnee in lignes])


def pid(update):
    return pseudonyme(update.effective_user.id)


def mots(ctx):
    return list(ctx.args or [])        # vide quand l'appel vient d'un bouton


async def exiger_profil(update):
    p = profils.lire(pid(update))
    if p is None:
        await envoyer(update, "Tapez d'abord /start pour donner votre accord.")
    return p


def texte_profil(p):
    noms = [base.produits[i]["nom"] for i in p["traitements"] if i in base.produits]
    lignes = ["👤 Votre profil", "", "💊 Traitements suivis :"]
    lignes += [f"  • {n}" for n in noms] or ["  aucun"]
    lignes += ["", "⚠️ Allergies :"]
    lignes += [f"  • {a}" for a in p["allergies"]] or ["  aucune"]
    lignes += ["", "🩺 Situations :"]
    for cond in contrats.CONDITIONS:
        v = p["conditions"].get(cond)
        lignes.append(f"  {'✅ oui' if v is True else '❌ non' if v is False else '❔ non renseignée'}"
                      f" : {LIBELLE_SITUATION[cond]}")
    return "\n".join(lignes + ["", "Modifier : /menu. Tout effacer : /supprimer."])


# ---------- commandes ----------

async def start(update, ctx):
    if profils.lire(pid(update)) is not None:
        await envoyer(update, TEXTE_MENU, boutons(MENU))
        return
    await envoyer(update, ACCUEIL, boutons([("J'accepte", "ok"), ("Je refuse", "non")]))


async def aide(update, ctx):
    await envoyer(update, AIDE)


async def menu(update, ctx):
    if await exiger_profil(update) is not None:
        await envoyer(update, TEXTE_MENU, boutons(MENU))


async def ajouter(update, ctx):
    """/ajouter <nom> : proposer les candidats en boutons, puis ajouter le traitement."""
    if await exiger_profil(update) is None:
        return
    nom = " ".join(mots(ctx))
    if not nom:
        await envoyer(update, "Indiquez le nom du traitement, par exemple : /ajouter coumadine")
        return
    await proposer_ajout(update, nom)


async def proposer_ajout(update, nom):
    """Un ou plusieurs traitements (« coumadine et glucophage ») : un choix par produit cité."""
    trouves, inconnus = await en_ecrivant(update, identifier_saisie, nom, base)  # LLM : ne bloque pas
    if not trouves:
        await envoyer(update, messages.REFUS_INCONNU)
        return
    if inconnus:
        await envoyer(update, "❔ Non reconnu dans notre base : " + ", ".join(inconnus) + ".")
    for t in trouves[:MAX_PRODUITS]:
        question = ("💊 Quel traitement suivez-vous ?" if len(trouves) == 1
                    else f"💊 « {t['nom']} » : quel traitement suivez-vous ?")
        await envoyer(update, question, boutons(
            [(c["nom"], f"ajout:{c['id']}") for c in t["candidats"]] + [("Aucun", "annuler")]))


async def retirer(update, ctx):
    """/retirer <nom> : retirer un traitement."""
    p = await exiger_profil(update)
    if p is None:
        return
    suivis = [base.produits[i] for i in p["traitements"] if i in base.produits]
    if nom := " ".join(mots(ctx)):
        ids = {c["id"] for c in await en_ecrivant(update, identifier, nom, base)}
        suivis = [s for s in suivis if s["id"] in ids]
    if not suivis:
        await envoyer(update, "Aucun traitement correspondant dans votre profil (voir /profil).")
        return
    await envoyer(update, "➖ Quel traitement retirer ?",
                  boutons([(s["nom"], f"retrait:{s['id']}") for s in suivis] + [("Annuler", "annuler")]))


async def allergie(update, ctx):
    """/allergie <nom> : enregistrer les clés données par profils.reconnaitre_allergie."""
    if await exiger_profil(update) is None:
        return
    nom = " ".join(mots(ctx))
    if not nom:
        await envoyer(update, "Indiquez la substance ou la famille, par exemple : /allergie penicillines")
        return
    await declarer_allergie(update, nom)


async def declarer_allergie(update, nom):
    cles = await en_ecrivant(update, reconnaitre_allergie, nom, base)
    if not cles:
        await envoyer(update, "❌ Allergie NON enregistrée : je ne trouve pas cette substance ou "
                              "cette famille dans ma base. Signalez-la à votre pharmacien.")
        return
    p = profils.lire(pid(update))
    profils.modifier(pid(update), "allergies", p["allergies"] + [k for k in cles if k not in p["allergies"]])
    await envoyer(update, "✅ Allergie enregistrée : " + ", ".join(cles) + ".")


async def situation(update, ctx):
    """/situation grossesse|allaitement|reins|enfant oui|non : remplir « conditions »."""
    if await exiger_profil(update) is None:
        return
    args = [normaliser(m) for m in mots(ctx)]
    if len(args) != 2 or args[0] not in SITUATIONS or args[1] not in ("oui", "non"):
        await envoyer(update, "Utilisation : /situation grossesse|allaitement|reins|enfant oui|non")
        return
    await enregistrer_situation(update, SITUATIONS[args[0]], args[1] == "oui")


async def enregistrer_situation(update, cond, valeur):
    p = profils.lire(pid(update))
    profils.modifier(pid(update), "conditions", {**p["conditions"], cond: valeur})
    await envoyer(update, f"✅ Situation enregistrée : {LIBELLE_SITUATION[cond]} : {'oui' if valeur else 'non'}.")


async def profil(update, ctx):
    """/profil : afficher traitements, allergies et situations."""
    if (p := await exiger_profil(update)) is not None:
        await envoyer(update, texte_profil(p))


async def supprimer(update, ctx):
    """/supprimer : effacer immédiatement toutes les données de l'utilisateur."""
    existait = profils.supprimer(pid(update))
    ctx.user_data.clear()
    await envoyer(update, "Toutes vos données ont été effacées. Tapez /start pour recommencer."
                  if existait else "Aucune donnée n'était enregistrée.")


async def photo(update, ctx):
    """Photo de boîte(s) : lecture en mémoire (jamais sur disque), puis confirmation.
    Un album arrive photo par photo : les photos du même album sont lues ensemble."""
    if await exiger_profil(update) is None:
        return
    fichier = await update.message.photo[-1].get_file()
    image = bytes(await fichier.download_as_bytearray())
    groupe = getattr(update.message, "media_group_id", None)
    if groupe is None:
        await lire_photos(update, ctx, [image])
        return
    albums = ctx.chat_data.setdefault("albums", {})
    if groupe in albums:                                  # photo suivante du même album
        albums[groupe].append(image)
        return
    albums[groupe] = [image]
    ctx.application.create_task(lire_album(update, ctx, groupe), update=update)


async def lire_album(update, ctx, groupe):
    await asyncio.sleep(ATTENTE_ALBUM)                     # laisser arriver les autres photos
    await lire_photos(update, ctx, ctx.chat_data.get("albums", {}).pop(groupe, []))


async def lire_photos(update, ctx, images):
    lu = await en_ecrivant(update, lire_medicaments, images)
    nombre = len(images)
    images.clear()                                        # les photos ne sont gardées nulle part
    if not lu["medicaments"]:
        await envoyer(update, messages.REFUS_PHOTO)
        return
    trouves, inconnus = trouver_produits(lu["medicaments"], base)
    noms = ", ".join(m["nom"] for m in lu["medicaments"])
    intro = f"📷 J'ai lu « {noms} »."
    if lu["photos_non_lues"] and nombre > 1:
        intro += " Photo(s) illisible(s) : n° " + ", ".join(map(str, lu["photos_non_lues"])) + "."
    await proposer_verification(update, ctx, trouves, inconnus, intro)


async def proposer_verification(update, ctx, trouves, inconnus, intro):
    """Un produit : « Est-ce bien ce produit ? ». Plusieurs : un choix par produit, puis une
    seule vérification de tous les produits choisis, entre eux et avec le profil."""
    if not trouves:
        await envoyer(update, messages.REFUS_INCONNU)
        return
    lignes = [intro] if intro else []
    if inconnus:
        lignes.append("❔ Non reconnu dans notre base : " + ", ".join(inconnus) + ".")
    if len(trouves) > MAX_PRODUITS:
        lignes.append(f"⚠️ Je vérifie les {MAX_PRODUITS} premiers produits seulement.")
        trouves = trouves[:MAX_PRODUITS]
    if len(trouves) == 1:
        lignes.append("Est-ce bien ce produit ?")
        await envoyer(update, "\n".join(lignes), boutons(
            [(c["nom"], f"verif:{c['id']}") for c in trouves[0]["candidats"]]
            + [("Aucun de ceux-ci", "annuler")]))
        return
    lignes.append(f"🔗 {len(trouves)} produits : je vais les vérifier ensemble et entre eux.")
    ctx.user_data["selection"] = {
        "restants": [{"nom": t["nom"], "ids": [c["id"] for c in t["candidats"]]} for t in trouves],
        "choisis": [], "total": len(trouves)}
    await envoyer(update, "\n".join(lignes))
    await prochain_choix(update, ctx)


async def prochain_choix(update, ctx):
    """Demande le produit suivant, ou lance la vérification quand tout est choisi."""
    sel = ctx.user_data.get("selection")
    if sel["restants"]:
        m = sel["restants"][0]
        rang = sel["total"] - len(sel["restants"]) + 1
        await envoyer(update, f"💊 ({rang}/{sel['total']}) « {m['nom']} » : lequel est-ce ?", boutons(
            [(base.produits[i]["nom"], f"choix:{i}") for i in m["ids"]]
            + [("Passer ce produit", "choix:-")]))
        return
    ctx.user_data.pop("selection")
    choisis = [base.produits[i] for i in dict.fromkeys(sel["choisis"])]
    if not choisis:
        await envoyer(update, "Aucun produit choisi. Vous pouvez retaper les noms.")
        return
    p = profils.lire(pid(update))
    await verifier(update, p, choisis[0] if len(choisis) == 1 else choisis)


async def choisir(update, ctx, ident):
    """Bouton « choix:<id> » (ou « choix:- » pour passer) pendant une sélection."""
    sel = ctx.user_data.get("selection")
    if not sel or not sel["restants"]:
        await envoyer(update, "Cette sélection n'est plus active : renvoyez les noms des produits.")
        return
    attendu = sel["restants"][0]["ids"]
    if ident != "-" and ident not in attendu:
        return                                            # ancien bouton : ignoré
    sel["restants"].pop(0)
    if ident != "-":
        sel["choisis"].append(ident)
    await prochain_choix(update, ctx)


async def texte(update, ctx):
    if await exiger_profil(update) is None:
        return
    message = update.message.text
    attente = ctx.user_data.pop("attente", None)          # réponse à un bouton du menu
    if attente == "ajouter":
        await proposer_ajout(update, message)
        return
    if attente == "allergie":
        await declarer_allergie(update, message)
        return
    numero = message.strip()
    if numero.isdigit() and 1 <= int(numero) <= len(MENU):    # numéro du menu tapé au clavier
        await choix_menu(update, ctx, MENU[int(numero) - 1][1].split(":")[1])
        return
    if conformite.est_demande_interdite(message):
        await envoyer(update, messages.REFUS_PRESCRIPTION)
        return
    trouves, inconnus = await en_ecrivant(update, identifier_saisie, message, base)
    await proposer_verification(update, ctx, trouves, inconnus, "🔎")


async def choix_menu(update, ctx, choix):
    if choix == "profil":
        await profil(update, ctx)
    elif choix in ("ajouter", "allergie"):
        ctx.user_data["attente"] = choix
        await envoyer(update, "Tapez le nom du traitement :" if choix == "ajouter"
                      else "Tapez la substance ou la famille (ex. penicillines) :")
    elif choix == "retirer":
        await retirer(update, ctx)
    elif choix == "situation":
        await envoyer(update, "Quelle situation voulez-vous renseigner ?",
                      boutons([(LIBELLE_SITUATION[c], f"sit:{c}") for c in contrats.CONDITIONS]))
    elif choix == "aide":
        await envoyer(update, AIDE)
    elif choix == "supprimer":
        await envoyer(update, "Effacer toutes vos données (profil, traitements, allergies) ?",
                      boutons([("🗑 Oui, tout effacer", "suppr"), ("Annuler", "annuler")]))


async def bouton(update, ctx):
    q = update.callback_query
    await q.answer()
    data = q.data or ""
    try:
        await q.edit_message_reply_markup(None)           # un bouton ne sert qu'une fois
    except Exception as e:                                # message trop ancien : sans importance
        log.debug("Boutons non retirés (%s).", type(e).__name__)
    if data == "ok":
        profils.creer(pid(update))
        await envoyer(update, "Merci !\n\n" + messages.LEGENDE)
        await envoyer(update, TEXTE_MENU, boutons(MENU))
    elif data == "non":
        await envoyer(update, "Compris : aucune donnée n'est enregistrée.")
    elif data == "annuler":
        await envoyer(update, "D'accord. Vous pouvez retaper le nom ou demander conseil à un pharmacien.")
    elif data == "suppr":
        await supprimer(update, ctx)
    elif data == "menu:aide" or data == "menu:supprimer":
        await choix_menu(update, ctx, data[5:])
    elif (p := profils.lire(pid(update))) is None:
        await envoyer(update, "Tapez d'abord /start pour donner votre accord.")
    elif data.startswith("menu:"):
        await choix_menu(update, ctx, data[5:])
    elif data.startswith("sit:") and data[4:] in contrats.CONDITIONS:
        await envoyer(update, f"{LIBELLE_SITUATION[data[4:]].capitalize()} : oui ou non ?", boutons(
            [("Oui", f"sitval:{data[4:]}:oui"), ("Non", f"sitval:{data[4:]}:non"), ("Annuler", "annuler")]))
    elif data.startswith("sitverif:"):                    # réponse à une question du rapport
        _, cond, rep, idents = data.split(":")
        ids = idents.split(",")
        if cond in contrats.CONDITIONS and rep in ("oui", "non") and all(i in base.produits for i in ids):
            await enregistrer_situation(update, cond, rep == "oui")
            produits = [base.produits[i] for i in ids]
            await verifier(update, profils.lire(pid(update)),
                           produits[0] if len(produits) == 1 else produits)
    elif data.startswith("choix:"):
        await choisir(update, ctx, data[6:])
    elif data.startswith("sitval:"):
        _, cond, rep = data.split(":")
        if cond in contrats.CONDITIONS and rep in ("oui", "non"):
            await enregistrer_situation(update, cond, rep == "oui")
    elif (produit := base.produits.get(data.partition(":")[2])) is None:
        await envoyer(update, messages.REFUS_INCONNU)
    elif data.startswith("ajout:"):
        if produit["id"] not in p["traitements"]:
            profils.modifier(pid(update), "traitements", p["traitements"] + [produit["id"]])
        await envoyer(update, f"✅ Traitement ajouté : {produit['nom']}.")
    elif data.startswith("retrait:"):
        profils.modifier(pid(update), "traitements", [i for i in p["traitements"] if i != produit["id"]])
        await envoyer(update, f"✅ Traitement retiré : {produit['nom']}.")
    elif data.startswith("verif:"):
        await verifier(update, p, produit)


async def verifier(update, p, produit):
    """Envoie la réponse (un produit, ou une liste vérifiée ensemble) ; si le rapport pose des
    questions, des boutons Oui / Non y répondent et relancent la vérification."""
    texte_reponse = await en_ecrivant(update, reponse, p, produit, base)
    ids = ",".join(x["id"] for x in (produit if isinstance(produit, list) else [produit]))
    questions = rapport(p, produit, base)["questions"]
    conditions = [c for c, q in moteur.QUESTIONS_CONDITION.items() if q in questions]
    clavier = boutons([(f"{LIBELLE_SITUATION[c].capitalize()} : {r}", f"sitverif:{c}:{r}:{ids}")
                       for c in conditions for r in ("oui", "non")]) if conditions else None
    await envoyer(update, texte_reponse, clavier)


async def erreur(update, ctx):
    log.error("Erreur pendant le traitement d'un message", exc_info=ctx.error)
    if update is not None and getattr(update, "effective_message", None):
        await update.effective_message.reply_text(
            "Une erreur est survenue. Réessayez dans un instant ; en cas d'urgence, "
            "demandez conseil à un pharmacien.")


async def declarer_commandes(app):
    await app.bot.set_my_commands([
        BotCommand("menu", "Ouvrir le menu"), BotCommand("profil", "Voir mon profil"),
        BotCommand("ajouter", "Ajouter un traitement"), BotCommand("retirer", "Retirer un traitement"),
        BotCommand("allergie", "Déclarer une allergie"), BotCommand("situation", "Ma situation"),
        BotCommand("aide", "Aide"), BotCommand("supprimer", "Effacer mes données")])


def main():
    load_dotenv()
    # Délais plus larges que ceux par défaut (5 s) : une connexion lente ou un réseau mobile
    # en démonstration ne doit pas faire échouer l'envoi d'une réponse.
    app = (Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"])
           .connect_timeout(20).read_timeout(30).write_timeout(30).pool_timeout(20)
           .get_updates_connect_timeout(20).get_updates_read_timeout(30)
           .post_init(declarer_commandes).build())
    for f in (start, aide, menu, ajouter, retirer, allergie, situation, profil, supprimer):
        app.add_handler(CommandHandler(f.__name__, f))
    app.add_handler(CallbackQueryHandler(bouton))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texte))
    app.add_error_handler(erreur)
    app.run_polling()


if __name__ == "__main__":
    main()
