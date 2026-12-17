"""Identification d'un produit à partir du texte saisi (nom commercial, DCI, synonyme).

Renvoie jusqu'à 3 candidats triés ; l'utilisateur confirme toujours avant l'analyse.
"""
import re
import unicodedata
from difflib import SequenceMatcher

SEUIL = 0.60   # en dessous : produit inconnu (refus motivé)


def normaliser(texte):
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\d+([.,]\d+)?\s*(mg|g|ml)?", " ", t)       # retire les dosages
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())


def identifier(texte, base):
    requete = normaliser(texte)
    if not requete:
        return []
    resultats = []
    for p in base.produits.values():
        noms = [p["nom"], *p.get("synonymes", []), *p["substances"]]
        score = max(SequenceMatcher(None, requete, normaliser(n)).ratio() for n in noms)
        if score >= SEUIL:
            resultats.append((round(score, 2), p))
    resultats.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in resultats[:3]]
