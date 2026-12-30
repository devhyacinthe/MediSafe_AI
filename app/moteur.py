"""Moteur de règles (lot C) : SEUL composant qui décide des alertes et de leur gravité (RM-01).

Entrée : Profil, Produit (ou liste de produits), Base. Sortie : Rapport (formats dans app/contrats.py).
Déterministe : mêmes entrées, même rapport.

Pour chaque substance du produit (dossier, 4.4 et 5.4) :
1. substance non documentée : alerte grise, sans autre conclusion ;
2. substance déjà présente dans un traitement : duplication (et pas d'interaction) ;
3. allergie déclarée à la substance ou à l'une de ses classes ;
4. contre-indication liée à une situation, ou question si elle n'est pas renseignée ;
5. interaction avec chaque autre substance des traitements suivis.
Plusieurs produits (analyser_plusieurs) : chacun passe les règles 1 à 5 face aux traitements,
et chaque paire de produits vérifiés est aussi comparée (règles 2 et 5).
Puis les alertes sont dédoublonnées, triées de la plus grave à la moins grave, et le
niveau du rapport est celui de la première.

Format v2 : une règle « classe:x » vise toute substance qui a x dans « classes » (géré par
base.vise). Une règle à « niveaux » garde sa « gravite » (la plus grave) ; les conditions
« si » de chaque niveau sont ajoutées à l'explication de l'alerte.
Vérifier : pytest tests/test_moteur.py
"""
from datetime import date

from app.contrats import FRAICHEUR_JOURS, ORDRE

# Libellés et questions par situation (clés = CONDITIONS de contrats.py).
LIBELLES_CONDITION = {
    "GROSSESSE": "grossesse",
    "ALLAITEMENT": "allaitement",
    "INSUFFISANCE_RENALE": "maladie des reins",
    "MOINS_DE_15_ANS": "enfant de moins de 15 ans",
}
QUESTIONS_CONDITION = {
    "GROSSESSE": "Êtes-vous enceinte ?",
    "ALLAITEMENT": "Allaitez-vous ?",
    "INSUFFISANCE_RENALE": "Avez-vous une maladie des reins ?",
    "MOINS_DE_15_ANS": "La personne qui prendra ce produit a-t-elle moins de 15 ans ?",
}
# Libellés des gravités, pour décrire les niveaux d'une règle.
LIBELLES_GRAVITE = {
    "CONTRE_INDICATION": "contre-indiquée",
    "DECONSEILLEE": "déconseillée",
    "PRECAUTION": "précaution d'emploi",
    "A_PRENDRE_EN_COMPTE": "à prendre en compte",
}


def _alerte(regle, type_, gravite, titre, explication, conduite, source):
    return {"regle": regle, "type": type_, "gravite": gravite, "titre": titre,
            "explication": explication, "conduite": conduite, "source": source}


def _explication(regle):
    """Explication de la règle ; avec « niveaux », les conditions de chaque niveau sont citées."""
    if not regle.get("niveaux"):
        return regle["explication"]
    niveaux = " ; ".join(f"{LIBELLES_GRAVITE[n['gravite']]} si {n['si']}"
                         for n in regle["niveaux"])
    return f"{regle['explication']} Le niveau dépend de la situation : {niveaux}."


def _alerte_non_documentee(sub):
    """Règle 1 : refus motivé (gris) pour une substance que la base ne permet pas d'analyser."""
    return _alerte(None, "NON_DOCUMENTEE", "INFORMATION_INSUFFISANTE",
                   f"{sub['nom']} : données insuffisantes",
                   "Notre base ne permet pas de conclure pour cette substance.",
                   "Demander l'avis d'un médecin ou d'un pharmacien.",
                   None)


def _alerte_duplication(produit, suivi, sub):
    """Règle 2 : la substance du produit est déjà présente dans un traitement suivi."""
    return _alerte(None, "DUPLICATION", "DECONSEILLEE",
                   f"{produit['nom']} + {suivi['nom']}",
                   f"Ces deux produits contiennent la même substance ({sub['nom']}) : "
                   "les prendre ensemble revient à la cumuler, avec un risque de surdosage.",
                   "Demander l'avis d'un médecin ou d'un pharmacien avant la prise.",
                   None)


def _alerte_allergie(produit, substance, allergie):
    """Règle 3 : allergie déclarée à la substance ou à sa classe (vient du profil, pas de la base)."""
    return _alerte(None, "ALLERGIE", "CONTRE_INDICATION",
                   f"{produit['nom']} : allergie à {allergie}",
                   f"Vous avez déclaré une allergie à « {allergie} » et ce produit contient "
                   f"{substance['nom']}, qui est concernée.",
                   "Ne pas prendre sans avoir consulté un médecin ou un pharmacien.",
                   None)


def _alerte_contre_indication(regle, produit, base):
    """Règle 4 : contre-indication liée à une situation déclarée ; textes et source viennent de la base."""
    situation = LIBELLES_CONDITION.get(regle["condition"], regle["condition"])
    return _alerte(regle["id"], "CONTRE_INDICATION", regle["gravite"],
                   f"{produit['nom']} : {situation}",
                   _explication(regle), regle["conduite"],
                   base.source(regle["source"]))


def _alerte_interaction(regle, produit, suivi, base):
    """Règle 5 : tout vient de la règle de la base (gravité, textes, source)."""
    return _alerte(regle["id"], "INTERACTION", regle["gravite"],
                   f"{produit['nom']} + {suivi['nom']}",
                   _explication(regle), regle["conduite"],
                   base.source(regle["source"]))


def _dedoublonner(alertes):
    """Garde la première alerte de chaque (type, règle, titre), dans l'ordre d'arrivée."""
    vues, uniques = set(), []
    for a in alertes:
        cle = (a["type"], a["regle"], a["titre"])
        if cle not in vues:
            vues.add(cle)
            uniques.append(a)
    return uniques


def _examiner(profil, produit, autres, base, alertes, questions):
    """Règles 1 à 5 pour un produit, face aux « autres » produits (traitements ou produits
    vérifiés en même temps). Ajoute aux listes alertes et questions."""
    for dci in produit["substances"]:
        sub = base.substances[dci]

        if not sub["documentee"]:                       # règle 1 : alerte grise, rien d'autre
            alertes.append(_alerte_non_documentee(sub))
            continue

        for autre in autres:
            for dci_autre in autre["substances"]:
                if dci_autre == dci:                    # règle 2 : duplication, pas d'interaction
                    alertes.append(_alerte_duplication(produit, autre, sub))
                    continue
                for r in base.interactions(dci, dci_autre):          # règle 5
                    alertes.append(_alerte_interaction(r, produit, autre, base))

        for a in profil["allergies"]:                   # règle 3 : substance ou une de ses classes
            if a in (dci, sub["classe"], *sub["classes"]):
                alertes.append(_alerte_allergie(produit, sub, a))

        for r in base.contre_indications(dci):          # règle 4 : True alerte, None question
            etat = profil["conditions"].get(r["condition"])
            if etat is True:
                alertes.append(_alerte_contre_indication(r, produit, base))
            elif etat is None:
                question = QUESTIONS_CONDITION.get(r["condition"])
                if question and question not in questions:
                    questions.append(question)


def _rapport(produits, alertes, questions, base, aujourd_hui):
    alertes = _dedoublonner(alertes)
    alertes.sort(key=lambda a: (ORDRE.index(a["gravite"]), a["titre"], a["regle"] or ""))
    niveau = alertes[0]["gravite"] if alertes else "AUCUNE_DOCUMENTEE"
    verifies = [{"id": p["id"], "nom": p["nom"]} for p in produits]
    return {"produit": {"id": "+".join(p["id"] for p in verifies),
                        "nom": " + ".join(p["nom"] for p in verifies)},
            "produits": verifies,
            "niveau": niveau,
            "alertes": alertes,
            "questions": questions,
            "version_base": base.version,
            "base_a_jour": (aujourd_hui - base.date).days <= FRAICHEUR_JOURS}


def analyser(profil, produit, base, aujourd_hui=None):
    """Un produit, face aux traitements du profil."""
    alertes, questions = [], []
    suivis = [base.produits[i] for i in profil["traitements"] if i in base.produits]
    _examiner(profil, produit, suivis, base, alertes, questions)
    return _rapport([produit], alertes, questions, base, aujourd_hui or date.today())


def analyser_plusieurs(profil, produits, base, aujourd_hui=None):
    """Plusieurs produits vérifiés ensemble : chacun face aux traitements du profil, ET chaque
    paire de produits entre eux (A+B, A+C, B+C), chaque paire une seule fois.
    Un produit déjà dans les traitements n'est compté qu'une fois."""
    uniques = list({p["id"]: p for p in produits}.values())
    if len(uniques) == 1:
        return analyser(profil, uniques[0], base, aujourd_hui)
    ids = {p["id"] for p in uniques}
    suivis = [base.produits[i] for i in profil["traitements"] if i in base.produits and i not in ids]
    alertes, questions = [], []
    for i, produit in enumerate(uniques):
        _examiner(profil, produit, suivis + uniques[i + 1:], base, alertes, questions)
    return _rapport(uniques, alertes, questions, base, aujourd_hui or date.today())
