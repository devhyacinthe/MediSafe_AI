"""Identification d'un produit à partir du texte saisi ou lu sur une photo (lot B).

extraire_medicaments() renvoie chaque médicament cité, avec les principes actifs
connus du LLM (liste vide s'il ne les connaît pas). Ces principes actifs ne sont
PAS vérifiés : le moteur de règles ne doit utiliser que ceux de la base.

Ces fonctions font un appel réseau (jusqu'à 8 s) : le bot les appelle avec
asyncio.to_thread pour ne pas bloquer les autres utilisateurs.
"""
import json
import logging
import os
import re
import unicodedata
from difflib import SequenceMatcher

from groq import APIError, Groq

MODELE_GROQ = "openai/gpt-oss-120b"       # par défaut ; LLM_MODELE dans .env le remplace
SEUIL_SIMILARITE = 0.72
# Mots trop génériques pour la comparaison mot à mot.
# Séparateurs entre plusieurs produits d'une même saisie (repli sans LLM).
SEPARATEURS = re.compile(r"\s*(?:[,;+/\n]|\bet\b|\bavec\b|&)\s*", re.IGNORECASE)
MOTS_IGNORES = {"principe", "principes", "actif", "actifs", "acide", "unknown"}

CONSIGNE = """Extract every medication named in the user's message.
Answer ONLY with this JSON:
{"medicaments": [{"nom": "", "principes_actifs": []}]}
"nom": the medication name exactly as the user wrote it.
"principes_actifs": its active ingredients as French INN names (DCI), from your
own knowledge. If you are not certain, use an empty list. Never guess.
If no medication is mentioned, answer {"medicaments": []}."""


def normaliser(texte):
    """Minuscules, sans accents ni dosage."""
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\d+([.,]\d+)?\s*(mg|g|ml)?", " ", t)
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())


def _appeler_llm(texte, cle_api):
    client = Groq(api_key=cle_api, timeout=8.0)
    modele = os.getenv("LLM_MODELE") or MODELE_GROQ
    requete = {
        "model": modele,
        "messages": [
            {"role": "system", "content": CONSIGNE},
            {"role": "user", "content": texte},
        ],
        "temperature": 0,
        "max_completion_tokens": 1024,
        "stream": False,
    }
    if "gpt-oss" in modele:
        requete["reasoning_effort"] = "low"

    contenu = client.chat.completions.create(**requete).choices[0].message.content
    donnees = json.loads(contenu[contenu.find("{"):contenu.rfind("}") + 1])
    return [
        {
            "nom": m["nom"].strip(),
            "principes_actifs": [p for p in m.get("principes_actifs") or []
                                 if isinstance(p, str) and p.strip()],
        }
        for m in donnees["medicaments"]
        if m.get("nom", "").strip()
    ]


def extraire_medicaments(texte):
    """[{"nom": ..., "principes_actifs": [...]}] pour chaque médicament saisi.

    Sans LLM (absent, en panne, réponse illisible ou vide), découpe le texte saisi
    aux séparateurs (virgule, « et », « + »…), sans principes actifs.
    """
    cle_api = os.getenv("LLM_API_KEY")
    if cle_api:
        try:
            if medicaments := _appeler_llm(texte, cle_api):
                return medicaments
        except (APIError, ValueError, KeyError, IndexError,
                AttributeError, TypeError) as erreur:
            logging.warning("Appel Groq impossible (%s).", type(erreur).__name__)
    # Sans LLM : découpage simple (« advil, kardegic », « advil et kardegic », « a + b »).
    noms = [n for n in SEPARATEURS.split(texte.strip()) if n.strip()]
    return [{"nom": n.strip(), "principes_actifs": []} for n in noms]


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
            if requete == nom:                       # nom exact : toujours en premier
                score = 2.0
                break
            if requete in nom or (len(nom) >= 4 and nom in requete):
                # « doli » -> doliprane (début d'un mot) passe avant « fer » -> déférasirox
                debut = any(m.startswith(requete) for m in nom.split()) or nom in requete
                score = max(score, 1.0 if debut else SEUIL_SIMILARITE)
                continue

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


def analyser_saisie(texte, base):
    """Chaque médicament saisi, ses principes actifs et ses candidats dans la base."""
    medicaments = extraire_medicaments(texte)
    for medicament in medicaments:
        medicament["candidats"] = _chercher(normaliser(medicament["nom"]), base)
    return medicaments


def identifier(texte, base):
    """Jusqu'à 3 produits de la base (même format qu'avant, pour le bot)."""
    trouves = {}
    for medicament in analyser_saisie(texte, base):
        for produit in medicament["candidats"]:
            trouves.setdefault(produit["id"], produit)
    # Rien trouvé : le LLM a pu mal lire, on cherche dans le texte saisi.
    return list(trouves.values())[:3] or _chercher(normaliser(texte), base)


def trouver_produits(medicaments, base, texte=""):
    """Pour chaque médicament lu (texte ou photo) : ses candidats dans la base.

    Renvoie (trouves, inconnus) : trouves = [{"nom", "candidats"}] (au plus 3 candidats,
    sans doublon d'un médicament à l'autre), inconnus = noms sans candidat.
    Le nom est cherché d'abord ; à défaut, chaque principe actif lu (le résultat est
    toujours confirmé par l'utilisateur, et le moteur n'utilise que les substances de la base).
    Si rien n'est trouvé, on cherche dans le texte saisi tel quel (le LLM a pu mal lire).
    """
    trouves, inconnus, vus = [], [], set()
    for m in medicaments:
        candidats = _chercher(normaliser(m["nom"]), base)
        for principe in m.get("principes_actifs") or []:
            if candidats:
                break
            candidats = _chercher(normaliser(principe), base)
        candidats = [c for c in candidats if c["id"] not in vus]
        if candidats:
            vus.update(c["id"] for c in candidats)
            trouves.append({"nom": m["nom"], "candidats": candidats})
        elif m["nom"] not in inconnus:
            inconnus.append(m["nom"])
    if not trouves and texte.strip() and (candidats := _chercher(normaliser(texte), base)):
        return [{"nom": texte.strip(), "candidats": candidats}], []
    return trouves, inconnus


def identifier_saisie(texte, base):
    """Texte saisi -> (trouves, inconnus), un élément par médicament cité."""
    return trouver_produits(extraire_medicaments(texte), base, texte)
