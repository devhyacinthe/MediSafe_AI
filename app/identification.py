"""Identification d'un produit à partir du texte saisi ou lu sur une photo (lot B).

Le LLM extrait le nom du médicament ; la base reste la seule source des candidats.
Si le LLM est absent, en panne, ne renvoie rien ou un nom absent de la base, on cherche
directement dans le texte saisi : le LLM ne peut qu'aider, jamais empêcher de trouver.

identifier() fait un appel réseau (jusqu'à 8 s) : le bot l'appelle avec asyncio.to_thread
pour ne pas bloquer les autres utilisateurs.
"""
import logging
import os
import re
import unicodedata
from difflib import SequenceMatcher

from groq import APIError, Groq

MODELE_GROQ = "openai/gpt-oss-120b"       # par défaut ; LLM_MODELE dans .env le remplace
SEUIL_SIMILARITE = 0.72
# Mots trop génériques pour la comparaison mot à mot.
MOTS_IGNORES = {"principe", "principes", "actif", "actifs", "acide", "unknown"}


def normaliser(texte):
    """Minuscules, sans accents ni dosage."""
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\d+([.,]\d+)?\s*(mg|g|ml)?", " ", t)
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())


def _extraire_medicament(texte, cle_api):
    # Le SDK Groq connaît déjà l'adresse de l'API.
    client = Groq(api_key=cle_api, timeout=8.0)
    modele = os.getenv("LLM_MODELE") or MODELE_GROQ
    requete = {
        "model": modele,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Extract the name of the medication mentioned in the message. "
                    "Output ONLY the medication name, or an empty string if no medication "
                    "is clearly mentioned. Do not add any extra text, explanation, or "
                    "formatting, and do not hallucinate or make anything up."
                ),
            },
            {"role": "user", "content": texte},
        ],
        "temperature": 0,
        "max_completion_tokens": 512,
        "stream": False,
    }
    if "gpt-oss" in modele:
        requete["reasoning_effort"] = "low"

    completion = client.chat.completions.create(**requete)
    return completion.choices[0].message.content or ""


def _chercher(requete, base):
    if not requete:
        return []

    candidats = []
    for ordre, produit in enumerate(base.produits.values()):
        noms = map(
            normaliser,
            [produit["nom"], *produit["synonymes"], *produit["substances"]],
        )
        score = 0.0
        for nom in noms:
            if not nom:
                continue
            if requete in nom or (len(nom) >= 4 and nom in requete):
                score = 1.0
                break

            score = max(score, SequenceMatcher(None, requete, nom).ratio())
            if len(requete) >= 4:
                score = max(
                    [
                        score,
                        *(
                            SequenceMatcher(None, mot_requete, mot_nom).ratio()
                            for mot_requete in requete.split()
                            if mot_requete not in MOTS_IGNORES
                            for mot_nom in nom.split()
                            if mot_nom not in MOTS_IGNORES
                        ),
                    ]
                )

        if score >= SEUIL_SIMILARITE:
            candidats.append((score, ordre, produit))

    candidats.sort(key=lambda resultat: (-resultat[0], resultat[1]))
    return [produit for _, _, produit in candidats[:3]]


def identifier(texte, base):
    """Extrait le médicament puis renvoie jusqu'à 3 produits de la base."""
    cle_api = os.getenv("LLM_API_KEY")
    if cle_api:
        try:
            medicament = _extraire_medicament(texte, cle_api)
        except (APIError, IndexError, AttributeError, TypeError) as erreur:
            logging.warning(
                "Appel Groq impossible (%s) ; recherche dans le texte original.",
                type(erreur).__name__,
            )
        else:
            if candidats := _chercher(normaliser(medicament), base):
                return candidats
            # Réponse vide ou nom absent de la base : on cherche dans le texte saisi.

    # Recherche locale : sans LLM, LLM en panne, ou LLM sans résultat utile.
    return _chercher(normaliser(texte), base)
