"""Lire les médicaments et leurs principes actifs sur une ou plusieurs photos.

Les photos sont envoyées en mémoire à un service de vision compatible OpenAI ; elles
ne sont jamais écrites sur disque. La configuration VISION_* est prioritaire, avec
LLM_* en repli pour l'adresse et la clé API.

Les fonctions font des appels réseau : le bot les appelle avec asyncio.to_thread.
"""
import base64
import json
import logging
import os

import httpx
from dotenv import load_dotenv

CONSIGNE = """You read photos of medication packaging. One photo may show SEVERAL
medications: list every one of them.
Answer ONLY with this JSON:
{"medicaments": [{"nom": "", "principes_actifs": [], "origine": ""}]}
"nom": the product name visibly printed, with its strength if visible.
"principes_actifs": the active ingredients printed on the packaging. If none is
visible, you may give them from your own knowledge, only if you are certain.
Otherwise use an empty list. Never guess.
"origine": "emballage" if read on the packaging, "connaissance" if from your
knowledge, "" if the list is empty.
If no medication name is readable, answer {"medicaments": []}."""


def _lire_une_photo(image, modele, url, cle_api):
    """Liste des médicaments d'une photo ; lève une exception si la lecture échoue."""
    contenu = base64.b64encode(image).decode("ascii")
    requete = {
        "model": modele,
        "messages": [
            {"role": "system", "content": CONSIGNE},
            {"role": "user", "content": [
                {"type": "text", "text": "List every medication in this photo."},
                {"type": "image_url",
                 "image_url": {"url": f"data:image/jpeg;base64,{contenu}"}},
            ]},
        ],
        "temperature": 0,
        "max_tokens": 1024,
        "stream": False,
    }
    if "qwen3" in modele:
        requete["reasoning_effort"] = "none"

    reponse = httpx.post(url, headers={"Authorization": f"Bearer {cle_api}"},
                         json=requete, timeout=8.0)
    reponse.raise_for_status()
    choix = reponse.json()["choices"][0]
    if choix.get("finish_reason") == "length":
        raise ValueError("réponse coupée")  # ne pas accepter une liste partielle
    texte = choix["message"]["content"]
    donnees = json.loads(texte[texte.find("{"):texte.rfind("}") + 1])

    medicaments = []
    for m in donnees["medicaments"]:
        nom = (m.get("nom") or "").strip()
        if not nom:
            continue
        # Une boîte sans principe actif lisible est gardée : son nom suffit pour la
        # chercher dans la base (seule source des substances utilisées par le moteur).
        principes = [p.strip() for p in m.get("principes_actifs") or []
                     if isinstance(p, str) and p.strip().casefold() not in {"", "unknown"}]
        origine = m.get("origine") if m.get("origine") == "emballage" else "connaissance"
        medicaments.append({"nom": nom, "principes_actifs": principes,
                            "origine": origine if principes else ""})
    return medicaments


def lire_medicaments(images: list[bytes]) -> dict:
    """{"medicaments": [...], "photos_non_lues": [numéros à partir de 1]}"""
    load_dotenv()
    modele = os.getenv("VISION_MODELE")
    base_url = os.getenv("VISION_BASE_URL") or os.getenv("LLM_BASE_URL")
    cle_api = os.getenv("VISION_API_KEY") or os.getenv("LLM_API_KEY")
    resultat = {"medicaments": [], "photos_non_lues": []}
    if not modele or not base_url or not cle_api:
        resultat["photos_non_lues"] = list(range(1, len(images) + 1))
        return resultat

    url = f"{base_url.rstrip('/')}/chat/completions"
    deja_vus = set()
    for numero, image in enumerate(images, start=1):
        try:
            trouves = _lire_une_photo(image, modele, url, cle_api) if image else []
        except (httpx.HTTPError, ValueError, KeyError, IndexError,
                TypeError, AttributeError) as erreur:
            logging.warning("Photo %d non lue (%s).", numero, type(erreur).__name__)
            trouves = []
        if not trouves:
            resultat["photos_non_lues"].append(numero)
        for medicament in trouves:
            cle = medicament["nom"].casefold()
            if cle not in deja_vus:  # même boîte photographiée deux fois
                deja_vus.add(cle)
                resultat["medicaments"].append({**medicament, "photo": numero})
    return resultat


def lire_nom(image: bytes):
    """Ancien format (texte) pour le bot : tous les médicaments, ou None."""
    lignes = []
    for m in lire_medicaments([image])["medicaments"]:
        principes = ", ".join(m["principes_actifs"])
        lignes.append(f"{m['nom']} (principe actif : {principes})" if principes else m["nom"])
    return " ; ".join(lignes) or None
