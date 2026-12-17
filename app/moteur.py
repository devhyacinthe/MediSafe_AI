"""Moteur de règles (lot C) : SEUL composant qui décide des alertes et de leur gravité (RM-01).

Entrée : Profil, Produit, Base. Sortie : Rapport (formats dans app/contrats.py).
Déterministe : mêmes entrées, même rapport. Le LLM ne fait que reformuler ce rapport.
"""
from datetime import date

from app.contrats import FRAICHEUR_JOURS, ORDRE

QUESTIONS = {
    "GROSSESSE": "Êtes-vous enceinte ? Répondez avec /situation grossesse oui|non.",
    "ALLAITEMENT": "Allaitez-vous ? Répondez avec /situation allaitement oui|non.",
    "INSUFFISANCE_RENALE": "Avez-vous une maladie des reins connue ? Répondez avec "
                           "/situation reins oui|non.",
    "MOINS_DE_15_ANS": "Le produit est-il pour une personne de moins de 15 ans ? Répondez "
                       "avec /situation enfant oui|non.",
}
LIBELLE_CONDITION = {"GROSSESSE": "grossesse", "ALLAITEMENT": "allaitement",
                     "INSUFFISANCE_RENALE": "maladie des reins",
                     "MOINS_DE_15_ANS": "moins de 15 ans"}
AVIS = "Demander l'avis d'un médecin ou d'un pharmacien."


def alerte(type_, gravite, titre, explication, conduite=AVIS, regle=None, source=None):
    return {"regle": regle, "type": type_, "gravite": gravite, "titre": titre,
            "explication": explication, "conduite": conduite, "source": source}


def depuis_regle(regle, titre, base):
    return alerte(regle["type"], regle["gravite"], titre, regle["explication"],
                  regle["conduite"], regle["id"], base.source(regle["source"]))


def analyser(profil, produit, base, aujourd_hui=None):
    aujourd_hui = aujourd_hui or date.today()
    conditions = profil.get("conditions", {})
    alertes, questions, vues = [], [], set()
    en_cours = {}                                   # substance -> nom du produit suivi
    for pid in profil["traitements"]:
        for dci in base.produits[pid]["substances"]:
            en_cours[dci] = base.produits[pid]["nom"]

    for dci in produit["substances"]:
        sub = base.substances[dci]
        # 1. Substance non documentée : refus motivé (gris), aucune autre conclusion
        if not sub["documentee"]:
            alertes.append(alerte("NON_DOCUMENTEE", "INFORMATION_INSUFFISANTE",
                                  f"{sub['nom']} : données insuffisantes",
                                  "Notre base ne permet pas de conclure pour cette substance."))
            continue
        # 2. Duplication : même substance déjà suivie
        if dci in en_cours:
            alertes.append(alerte("DUPLICATION", "DECONSEILLEE",
                                  f"{sub['nom']} déjà présent dans {en_cours[dci]}",
                                  "Prendre deux fois la même substance expose à un surdosage."))
        # 3. Allergie déclarée (substance ou classe)
        if {dci, sub["classe"]} & set(profil["allergies"]):
            alertes.append(alerte("ALLERGIE", "CONTRE_INDICATION",
                                  f"Allergie déclarée : {sub['nom']}",
                                  "Votre profil indique une allergie à cette substance "
                                  "ou à sa famille.", "Ne pas prendre ce produit."))
        # 4. Contre-indications liées à une situation (question si non renseignée)
        for r in base.contre_indications(dci):
            etat = conditions.get(r["condition"])
            if etat is None:
                questions.append(QUESTIONS[r["condition"]])
            elif etat:
                alertes.append(depuis_regle(
                    r, f"{sub['nom']} et {LIBELLE_CONDITION[r['condition']]}", base))
        # 5. Interactions avec chaque substance suivie (sauf elle-même : vue en 2)
        for autre, nom in en_cours.items():
            if autre == dci:
                continue
            for r in base.interactions(dci, autre):
                if (r["id"], autre) not in vues:
                    vues.add((r["id"], autre))
                    alertes.append(depuis_regle(r, f"{produit['nom']} + {nom}", base))

    alertes.sort(key=lambda a: ORDRE.index(a["gravite"]))
    return {"produit": {"id": produit["id"], "nom": produit["nom"]},
            "niveau": alertes[0]["gravite"] if alertes else "AUCUNE_DOCUMENTEE",
            "alertes": alertes,
            "questions": sorted(set(questions)),
            "version_base": base.version,
            "base_a_jour": (aujourd_hui - base.date).days <= FRAICHEUR_JOURS}
