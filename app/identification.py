"""Identification d'un produit à partir du texte saisi ou lu sur une photo (lot B).

Version minimale : seuls les noms exacts (nom, synonyme, dci) sont reconnus.

À DÉVELOPPER (dossier, 5.2) : tolérer les fautes de frappe, trier les candidats du plus
proche au moins proche et écarter ceux qui sont trop éloignés.
Vérifier : pytest tests/test_identification.py --runxfail
"""
import re
import unicodedata


def normaliser(texte):
    """Minuscules, sans accents ni dosage."""
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\d+([.,]\d+)?\s*(mg|g|ml)?", " ", t)
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())


def identifier(texte, base):
    """Renvoie au plus 3 produits candidats ; liste vide si le produit est inconnu."""
    requete = normaliser(texte)
    if not requete:
        return []
    return [p for p in base.produits.values()
            if requete in map(normaliser, [p["nom"], *p["synonymes"], *p["substances"]])][:3]
