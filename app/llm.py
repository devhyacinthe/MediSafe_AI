"""Reformulation du rapport en français simple par un LLM (lot D, dossier 5.5).

API compatible OpenAI : POST <adresse>/chat/completions, avec httpx.
- Configuration (.env) : LLM_API_KEY (obligatoire), LLM_BASE_URL et LLM_MODELE (facultatifs,
  Groq et openai/gpt-oss-120b par défaut).
- Envoie UNIQUEMENT le rapport du moteur, jamais le profil ni un identifiant (RM-12).
- Le LLM ne décide de rien (RM-01) : il reformule. Sa réponse passe ensuite par
  conformite.controler (RM-11) ; si elle est refusée, le message préétabli part.
- Délai maximal : 8 secondes. Toute panne renvoie None : le bot reste utilisable sans LLM.
"""

import json
import logging
import os

import httpx

URL_DEFAUT = "https://api.groq.com/openai/v1"
MODELE_DEFAUT = "openai/gpt-oss-120b"
DELAI_SECONDES = 8

INSTRUCTION_SYSTEME = """Tu reformules en français simple le rapport d'un moteur de règles sur les \
médicaments, pour un patient sans connaissances médicales.

Règles absolues :
- Reprends TOUTES les alertes du rapport, avec leur gravité, sans en ajouter, en retirer ni \
changer leur gravité. S'il n'y a aucune alerte, ne dis jamais que le produit est sans risque.
- N'autorise jamais une prise, ne dis jamais qu'une association est sans danger.
- Ne prescris rien, ne donne aucune dose, durée ou fréquence de prise.
- Ne propose aucun autre médicament, ne conseille ni d'arrêter ni de modifier un traitement.
- Ne pose aucun diagnostic.
- Si le rapport contient des questions, pose-les telles quelles.
- Termine en invitant à demander l'avis d'un médecin ou d'un pharmacien.
- Pas de formules impératives du type « prenez », « arrêtez », « remplacez ».
- 120 mots au maximum, phrases courtes, sans titre ni tableau. N'ajoute pas les sources : \
elles sont affichées après ton texte."""


def _config():
    """Lit la configuration à chaque appel (les tests et SC-7 changent la clé)."""
    cle = (os.getenv("LLM_API_KEY") or "").strip()
    if not cle:
        return None
    adresse = (os.getenv("LLM_BASE_URL") or "").strip() or URL_DEFAUT
    modele = (os.getenv("LLM_MODELE") or "").strip() or MODELE_DEFAUT
    return adresse.rstrip("/"), cle, modele


def reformuler(rapport):
    """Renvoie le texte reformulé par le LLM, ou None (absent, panne, délai, quota)."""
    config = _config()
    if config is None:
        return None
    adresse, cle, modele = config

    # Le rapport seul : pas de profil, pas d'identifiant utilisateur (RM-12).
    corps = {
        "model": modele,
        "messages": [
            {"role": "system", "content": INSTRUCTION_SYSTEME},
            {"role": "user",
             "content": "Rapport du moteur :\n" + json.dumps(rapport, ensure_ascii=False)},
        ],
        "temperature": 0.2,
        "max_tokens": 1500,
    }
    try:
        reponse = httpx.post(
            f"{adresse}/chat/completions",
            headers={"Authorization": f"Bearer {cle}"},
            json=corps,
            timeout=DELAI_SECONDES,
        )
        reponse.raise_for_status()                      # dont 429 : quota atteint
        texte = reponse.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as erreur:
        logging.warning("Reformulation impossible (%s) : message préétabli.",
                        type(erreur).__name__)
        return None

    if not isinstance(texte, str) or not texte.strip():
        return None
    return texte.strip()
