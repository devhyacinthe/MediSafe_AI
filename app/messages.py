"""Textes préétablis. Le bot reste sûr même sans LLM (message de repli)."""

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
AVERTISSEMENT = ("ℹ️ MediSafe AI informe mais ne prescrit pas et ne pose pas de diagnostic. "
                 "Demandez toujours l'avis d'un médecin ou d'un pharmacien.")

REFUS_INCONNU = ("Je ne reconnais pas ce produit dans notre base. Vérifiez l'orthographe. "
                 "En cas de doute, demandez à un pharmacien.")
REFUS_PHOTO = ("Je n'arrive pas à lire le nom sur cette photo. Cadrez bien le nom du produit, "
               "évitez les reflets, ou tapez simplement le nom.")
REFUS_PRESCRIPTION = ("Je ne peux pas vous dire quoi prendre, à quelle dose, ni par quoi "
                      "remplacer un médicament, et je ne pose pas de diagnostic. "
                      "Demandez à un médecin ou à un pharmacien.")


def message_preetabli(rapport):
    """Message de repli, construit uniquement à partir du rapport du moteur."""
    lignes = [f"Produit : {rapport['produit']['nom']}", ""]
    if not rapport["alertes"]:
        lignes.append(f"{COULEUR[rapport['niveau']]} {LIBELLE[rapport['niveau']]}.")
    for a in rapport["alertes"]:
        lignes += [f"{COULEUR[a['gravite']]} {LIBELLE[a['gravite']]} : {a['titre']}",
                   a["explication"], f"➡️ {a['conduite']}", ""]
    lignes += [f"❓ {q}" for q in rapport["questions"]]
    return "\n".join(lignes).strip()


def pied(rapport):
    """Ajouté à toute réponse : sources, version de la base, orientation, avertissement."""
    sources = sorted({a["source"] for a in rapport["alertes"] if a["source"]})
    lignes = (["Sources : " + " ; ".join(sources)] if sources else [])
    lignes.append(f"Base : version {rapport['version_base']}.")
    if not rapport["base_a_jour"]:
        lignes.append("⚠️ Base de plus de 30 jours : informations à confirmer.")
    lignes += ["👉 " + ORIENTATION[rapport["niveau"]], AVERTISSEMENT]
    return "\n".join(lignes)
