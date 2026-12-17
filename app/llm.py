"""Reformulation du rapport en français simple par un LLM (fournisseur remplaçable).

Le LLM reçoit UNIQUEMENT le rapport du moteur (aucune donnée identifiante) et ne
décide de rien. Renvoie None si le LLM n'est pas configuré ou ne répond pas :
le bot envoie alors le message préétabli.
"""
import json
import logging
import os

import httpx

INSTRUCTION = """Tu es MediSafe AI, un assistant d'information sur les médicaments.
Tu n'es ni médecin ni pharmacien.
- Reformule UNIQUEMENT les alertes du RAPPORT, en français simple, en phrases courtes.
- N'ajoute, ne retire et ne change la gravité d'aucune alerte.
- Ne dis jamais qu'un produit peut être pris sans risque.
- Ne prescris rien, ne pose aucun diagnostic, ne propose aucun autre médicament.
- Termine en conseillant de demander l'avis d'un pharmacien ou d'un médecin.
- 100 mots au maximum."""


def reformuler(rapport):
    url, cle, modele = (os.getenv("LLM_BASE_URL"), os.getenv("LLM_API_KEY"),
                        os.getenv("LLM_MODELE"))
    if not (url and modele):
        return None
    donnees = {k: rapport[k] for k in ("produit", "niveau", "alertes", "questions")}
    try:
        r = httpx.post(f"{url.rstrip('/')}/chat/completions", timeout=8,
                       headers={"Authorization": f"Bearer {cle}"},
                       json={"model": modele, "temperature": 0.1, "max_tokens": 350,
                             "messages": [{"role": "system", "content": INSTRUCTION},
                                          {"role": "user", "content": "RAPPORT : " +
                                           json.dumps(donnees, ensure_ascii=False)}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:  # panne, quota, délai dépassé
        logging.warning("LLM indisponible : %s", e)
        return None
