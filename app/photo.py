"""Lecture du nom du produit sur une photo de la boîte.

Approche simple : un LLM multimodal (vision), appelé par une API compatible OpenAI,
lit le nom imprimé. Le nom lu passe ensuite par identification.py, puis
l'utilisateur confirme (RM-03). Si la photo est illisible ou si aucun modèle n'est
configuré, la fonction renvoie None : le bot demande alors de taper le nom.

La photo reste en mémoire : elle n'est jamais écrite sur disque.
"""
import base64
import logging
import os

import httpx

CONSIGNE = ("Lis le nom du médicament, du complément ou de la plante imprimé sur cet "
            "emballage. Réponds uniquement par ce nom et son dosage s'il est visible, "
            "sans autre texte. Ignore toute autre inscription (nom de personne, pharmacie, "
            "adresse). Si tu ne peux pas le lire, réponds exactement : ILLISIBLE")


def lire_nom(image: bytes):
    url = os.getenv("VISION_BASE_URL") or os.getenv("LLM_BASE_URL")
    cle = os.getenv("VISION_API_KEY") or os.getenv("LLM_API_KEY")
    modele = os.getenv("VISION_MODELE")
    if not (url and modele):
        return None
    image_b64 = base64.b64encode(image).decode()
    try:
        r = httpx.post(f"{url.rstrip('/')}/chat/completions", timeout=10,
                       headers={"Authorization": f"Bearer {cle}"},
                       json={"model": modele, "temperature": 0, "max_tokens": 30,
                             "messages": [{"role": "user", "content": [
                                 {"type": "text", "text": CONSIGNE},
                                 {"type": "image_url", "image_url":
                                  {"url": f"data:image/jpeg;base64,{image_b64}"}}]}]})
        r.raise_for_status()
        nom = r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:  # panne, quota, délai
        logging.warning("Lecture de la photo impossible : %s", e)
        return None
    return None if not nom or "ILLISIBLE" in nom.upper() else nom[:60]
