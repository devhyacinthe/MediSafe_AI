"""Filtre de conformité : contrôle toute réponse du LLM avant envoi.

Une seule violation suffit pour écarter la réponse et envoyer le message préétabli.
"""
import re

INTERDIT = {
    "autorisation": r"vous pouvez (le |la )?prendre|sans (aucun )?(danger|risque)|"
                    r"aucun risque|pas de risque",
    "modification": r"\b(arr[eê]tez|cessez|diminuez|augmentez) (votre|le|la|ce)\b",
    "prescription": r"(?<!ne )\bprenez\b(?! pas)|je vous (conseille|recommande) de prendre|"
                    r"\bposologie\b",
    "alternative": r"\b(remplacez|à la place|plutôt)\b",
    "diagnostic": r"\bvous (avez|souffrez d)",
}
DEMANDE_INTERDITE = re.compile(
    r"que (dois|peux)[- ]je prendre|quoi prendre|quelle dose|combien de comprim|"
    r"par quoi (le )?remplacer|à la place de|quelle maladie|diagnostic", re.I)


def est_demande_interdite(message):
    return bool(DEMANDE_INTERDITE.search(message))


def controler(texte, rapport):
    """Liste des violations (vide si le texte est conforme)."""
    violations = [nom for nom, motif in INTERDIT.items() if re.search(motif, texte, re.I)]
    grave = rapport["niveau"] in ("CONTRE_INDICATION", "DECONSEILLEE")
    if grave and not re.search(r"médecin|pharmacien", texte, re.I):
        violations.append("orientation_absente")
    return violations
