"""Textes préétablis et mise en page des réponses. Le bot reste sûr même sans LLM.

Toute réponse de vérification a la même forme, avec ou sans LLM :
  bandeau de couleur (niveau du rapport) et produit vérifié ;
  une ligne colorée par alerte : le moteur décide, le texte ne fait que l'afficher ;
  le détail de chaque alerte (message préétabli) ou le texte du LLM (« En clair ») ;
  les questions, puis le pied : orientation, sources, version de la base, avertissement.
"""

COULEUR = {"CONTRE_INDICATION": "🔴", "DECONSEILLEE": "🟠", "PRECAUTION": "🟡",
           "A_PRENDRE_EN_COMPTE": "🔵", "INFORMATION_INSUFFISANTE": "⚪",
           "AUCUNE_DOCUMENTEE": "🟢"}
LIBELLE = {"CONTRE_INDICATION": "Association contre-indiquée",
           "DECONSEILLEE": "Association déconseillée",
           "PRECAUTION": "Précaution d'emploi",
           "A_PRENDRE_EN_COMPTE": "À prendre en compte",
           "INFORMATION_INSUFFISANTE": "Information insuffisante pour conclure",
           "AUCUNE_DOCUMENTEE": "Aucune interaction trouvée dans notre base"}
ORIENTATION = {
    "CONTRE_INDICATION": "Ne prenez pas ce produit sans avoir consulté un médecin "
                         "ou un pharmacien.",
    "DECONSEILLEE": "Demandez l'avis d'un pharmacien ou d'un médecin avant de le prendre.",
    "PRECAUTION": "Parlez-en à votre pharmacien : des précautions sont nécessaires.",
    "A_PRENDRE_EN_COMPTE": "Signalez-le à votre pharmacien.",
    "INFORMATION_INSUFFISANTE": "Nous ne pouvons pas conclure : demandez conseil "
                                "à un pharmacien.",
    "AUCUNE_DOCUMENTEE": "L'absence d'alerte ne garantit pas l'absence de risque : "
                         "en cas de doute, demandez à un pharmacien.",
}
# Sens de chaque couleur, du plus grave au moins grave (aide et accueil).
SENS = {"CONTRE_INDICATION": "ne pas associer sans avis médical",
        "DECONSEILLEE": "à éviter sans avis d'un professionnel",
        "PRECAUTION": "possible, mais avec des précautions",
        "A_PRENDRE_EN_COMPTE": "à signaler à votre pharmacien",
        "INFORMATION_INSUFFISANTE": "notre base ne permet pas de conclure",
        "AUCUNE_DOCUMENTEE": "rien trouvé dans notre base (ce n'est pas une garantie)"}
LEGENDE = "🎨 Les couleurs des alertes :\n" + "\n".join(
    f"{COULEUR[g]} {LIBELLE[g]} : {SENS[g]}" for g in COULEUR)

AVERTISSEMENT = ("ℹ️ MediSafe AI informe mais ne prescrit pas et ne pose pas de diagnostic. "
                 "Demandez toujours l'avis d'un médecin ou d'un pharmacien.")
TRAIT = "━━━━━━━━━━━━━━━"

REFUS_INCONNU = ("❔ Je ne reconnais pas ce produit dans notre base. Vérifiez l'orthographe. "
                 "En cas de doute, demandez à un pharmacien.")
REFUS_PHOTO = ("📷 Je n'arrive pas à lire le nom sur cette photo. Cadrez bien le nom du produit, "
               "évitez les reflets, ou tapez simplement le nom.")
REFUS_PRESCRIPTION = ("🚫 Je ne peux pas vous dire quoi prendre, à quelle dose, ni par quoi "
                      "remplacer un médicament, et je ne pose pas de diagnostic. "
                      "Demandez à un médecin ou à un pharmacien.")


def entete(rapport):
    """Bandeau : couleur et libellé du niveau, en capitales, puis le produit vérifié."""
    niveau = rapport["niveau"]
    return (f"{COULEUR[niveau] * 3}  {LIBELLE[niveau].upper()}\n"
            f"💊 {rapport['produit']['nom']}")


def _nombre(alertes):
    return f"{len(alertes)} alerte" + ("s" if len(alertes) > 1 else "") + " :"


def resume_alertes(rapport):
    """Une ligne colorée par alerte (utilisée quand le LLM explique en clair)."""
    alertes = rapport["alertes"]
    if not alertes:
        return ""
    return "\n".join([_nombre(alertes)] + [
        f"{COULEUR[a['gravite']]} {LIBELLE[a['gravite']]} : {a['titre']}" for a in alertes])


def detail_alertes(rapport):
    """Un bloc par alerte : couleur, gravité, titre, pourquoi, que faire."""
    alertes = rapport["alertes"]
    if not alertes:
        return ""
    blocs = [_nombre(alertes)]
    for a in alertes:
        blocs.append(f"{COULEUR[a['gravite']]} {LIBELLE[a['gravite']]}\n"
                     f"{a['titre']}\n"
                     f"• Pourquoi : {a['explication']}\n"
                     f"• Que faire : {a['conduite']}")
    return "\n\n".join(blocs)


def questions(rapport):
    if not rapport["questions"]:
        return ""
    return "\n".join(["❓ Une information manque pour être complet :"]
                     + [f"• {q}" for q in rapport["questions"]]
                     + ["Répondez avec les boutons ci-dessous (ou /situation)."])


def message_preetabli(rapport):
    """Message de repli, construit uniquement à partir du rapport du moteur."""
    return _assembler(rapport, detail_alertes(rapport))


def message_avec_llm(rapport, texte_llm):
    """Les alertes colorées du moteur restent affichées ; le LLM n'ajoute qu'une explication."""
    return _assembler(rapport, resume_alertes(rapport), f"💬 En clair :\n{texte_llm.strip()}")


def _assembler(rapport, *parties):
    morceaux = [entete(rapport), TRAIT, *parties, questions(rapport)]
    return "\n\n".join(m for m in morceaux if m)


def pied(rapport):
    """Ajouté à toute réponse : orientation, sources, version de la base, avertissement."""
    sources = sorted({a["source"] for a in rapport["alertes"] if a["source"]})
    lignes = [TRAIT, "👉 " + ORIENTATION[rapport["niveau"]], ""]
    if sources:
        lignes.append("📚 Sources : " + " ; ".join(sources))
    lignes.append(f"🗂 Base : version {rapport['version_base']}.")
    if not rapport["base_a_jour"]:
        lignes.append("⚠️ Base de plus de 30 jours : informations à confirmer.")
    lignes += ["", AVERTISSEMENT]
    return "\n".join(lignes)
