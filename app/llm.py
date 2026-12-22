"""Reformulation du rapport en français simple par un LLM (lot D).

À DÉVELOPPER (dossier, 5.5) : appeler une API compatible OpenAI
(POST <adresse>/chat/completions, avec httpx.post).
- Configuration : LLM_BASE_URL, LLM_API_KEY, LLM_MODELE.
- Envoyer UNIQUEMENT le rapport, jamais le profil ni un identifiant (RM-12).
- L'instruction système interdit d'ajouter, de retirer ou de reclasser une alerte,
  d'autoriser une prise, de prescrire et de proposer un autre médicament.
- Délai maximal : 8 secondes.
"""

import json
import os
import requests

URL_DEFAUT = "https://api.groq.com/openai/v1"
MODELE_DEFAUT = "openai/gpt-oss-120b"
DELAI_SECONDES = 8


def _config():
    """Lit la configuration à chaque appel (pratique pour les tests : SC-7)."""
    cle = os.getenv("LLM_CLE", "").strip()
    modele = os.getenv("LLM_MODELE", "").strip() or MODELE_DEFAUT
    adresse = os.getenv("LLM_ADRESSE", "").strip() or URL_DEFAUT
    if not cle:
        return None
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
            {
                "role": "user",
                "content": "Rapport du moteur :\n"
                + json.dumps(rapport, ensure_ascii=False),
            },
        ],
        "temperature": 0.2,
        "max_tokens": 1500,
    }
    try:
        reponse = requests.post(
            f"{adresse}/chat/completions",
            headers={"Authorization": f"Bearer {cle}"},
            json=corps,
            timeout=DELAI_SECONDES,
        )
        if reponse.status_code != 200:  # dont 429 : quota atteint
            return None
        texte = reponse.json()["choices"][0]["message"]["content"]
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None

    if not isinstance(texte, str) or not texte.strip():
        return None
    return texte.strip()
