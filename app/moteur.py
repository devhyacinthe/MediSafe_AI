"""Moteur de règles (lot C) : SEUL composant qui décide des alertes et de leur gravité (RM-01).

Entrée : Profil, Produit, Base. Sortie : Rapport (formats dans app/contrats.py).
Déterministe : mêmes entrées, même rapport.

Version minimale : renvoie toujours « information insuffisante ». Elle ne doit jamais
renvoyer AUCUNE_DOCUMENTEE tant que les risques ne sont pas réellement analysés.

À DÉVELOPPER (dossier, 4.4 et 5.4), pour chaque substance du produit :
1. substance non documentée : alerte grise, sans autre conclusion ;
2. substance déjà présente dans un traitement : duplication ;
3. allergie déclarée à la substance ou à sa classe ;
4. contre-indication liée à une situation, ou question si elle n'est pas renseignée ;
5. interaction avec chaque autre substance des traitements suivis.
Puis trier les alertes de la plus grave à la moins grave et en déduire le niveau.
Format v2 : une règle « classe:x » vise toute substance qui a x dans « classes » (déjà géré
par base.vise). Si une règle a des « niveaux », sa « gravite » est la plus grave : garder
cette gravité et citer les conditions « si » dans l'explication de l'alerte.
Fonctions utiles de base.py : base.contre_indications, base.interactions, base.source.
Vérifier : pytest tests/test_moteur.py --runxfail
"""
from datetime import date

from app.contrats import FRAICHEUR_JOURS


def analyser(profil, produit, base, aujourd_hui=None):
    aujourd_hui = aujourd_hui or date.today()
    alertes = [{"regle": None, "type": "NON_DOCUMENTEE", "gravite": "INFORMATION_INSUFFISANTE",
                "titre": "Analyse non disponible",
                "explication": "Le moteur de règles est en cours de développement : "
                               "aucun risque n'a été vérifié.",
                "conduite": "Demander l'avis d'un médecin ou d'un pharmacien.",
                "source": None}]
    return {"produit": {"id": produit["id"], "nom": produit["nom"]},
            "niveau": alertes[0]["gravite"],
            "alertes": alertes,
            "questions": [],
            "version_base": base.version,
            "base_a_jour": (aujourd_hui - base.date).days <= FRAICHEUR_JOURS}
