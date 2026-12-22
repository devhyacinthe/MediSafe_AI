"""Lecture du nom du produit sur une photo de la boîte (lot B).

À DÉVELOPPER (dossier, 5.3) : envoyer l'image à un modèle de vision, par une API compatible
OpenAI (POST <adresse>/chat/completions, avec httpx.post).
- Configuration : VISION_MODELE, VISION_BASE_URL, VISION_API_KEY ; à défaut d'adresse ou de
  clé, reprendre LLM_BASE_URL et LLM_API_KEY.
- Consigne stricte au modèle : uniquement le nom et le dosage, ou « ILLISIBLE ».
- La photo reste en mémoire : ne jamais l'écrire sur disque.
Vérifier : pytest tests/test_photo.py --runxfail
"""
import base64
import logging
import os
import re

import httpx
from dotenv import load_dotenv


def _extraire_champ(texte, libelles):
    libelles_regex = "|".join(re.escape(libelle) for libelle in libelles)
    correspondance = re.search(
        rf"^\s*(?:{libelles_regex})\s*:\s*(.+?)\s*$",
        texte,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    return correspondance.group(1).strip() if correspondance else None


def lire_nom(image: bytes):
    """Renvoie le nom et le principe actif lus, ou None si la lecture échoue."""
    load_dotenv()
    modele = os.getenv("VISION_MODELE")
    base_url = os.getenv("VISION_BASE_URL") or os.getenv("LLM_BASE_URL")
    cle_api = os.getenv("VISION_API_KEY") or os.getenv("LLM_API_KEY")
    if not modele or not base_url or not cle_api or not image:
        return None

    base64_image = base64.b64encode(image).decode("ascii")
    url = f"{base_url.rstrip('/')}/chat/completions"
    requete = {
        "model": modele,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Read ONLY the information visibly printed on the medication packaging."
                    "Do not infer missing details, assume anything, or hallucinate. Respond on exactly two lines:"
                    "Name:" 
                    "Active ingredient: <visible name(s), or UNKNOWN>'"
                  "If no medication is recognizable, output ONLY 'UNREADABLE"
                      ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Read ONLY the visibly printed product name and active ingredient. Do not infer or hallucinate anything."},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        },
                    },
                ],
            },
        ],
        "temperature": 0,
        "max_tokens": 128,
        "stream": False,
    }

    try:
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {cle_api}"},
            json=requete,
            timeout=8.0,
        )
        response.raise_for_status()
        donnees = response.json()
    except httpx.HTTPError as erreur:
        logging.warning("Lecture de photo impossible (%s).", type(erreur).__name__)
        return None
    except ValueError:
        logging.warning("Réponse JSON invalide du service de vision.")
        return None

    choix = donnees.get("choices") if isinstance(donnees, dict) else None
    if not isinstance(choix, list) or not choix or not isinstance(choix[0], dict):
        logging.warning("Réponse invalide du service de vision : choix manquant.")
        return None
    message = choix[0].get("message")
    contenu = message.get("content") if isinstance(message, dict) else None
    if not isinstance(contenu, str):
        logging.warning("Réponse invalide du service de vision : texte manquant.")
        return None

    contenu = contenu.strip()
    if contenu.casefold() == "illisible":
        return None

    nom = _extraire_champ(contenu, ("Nom", "Nom du produit", "Médicament"))
    principe_actif = _extraire_champ(
        contenu,
        ("Principe actif", "Principes actifs", "Substance active"),
    )
    if not nom or not principe_actif:
        logging.warning("Réponse de vision incomplète : nom ou principe actif manquant.")
        return None

    return f"{nom} (principe actif : {principe_actif})"
