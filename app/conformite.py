"""Filtre de conformité (lot D) : contrôle toute réponse du LLM avant envoi (RM-11).

À DÉVELOPPER (dossier, 5.5). Vérifier : pytest tests/test_conformite_et_service.py --runxfail
"""


def est_demande_interdite(message):
    """Vrai si l'utilisateur demande une prescription, une dose, une alternative ou un
    diagnostic (« que dois-je prendre », « quelle dose »...).

    À DÉVELOPPER : pour l'instant, rien n'est détecté.
    """
    return False


def controler(texte, rapport):
    """Liste des violations du texte (vide si le texte est conforme).

    À DÉVELOPPER : signaler toute autorisation, arrêt de traitement, prescription,
    alternative ou diagnostic, et l'absence d'orientation vers un médecin ou un pharmacien
    pour une alerte rouge ou orange.
    Par sécurité, la version minimale rejette tout : le message préétabli est envoyé.
    """
    return ["filtre_non_developpe"]
