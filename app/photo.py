"""Lecture du nom du produit sur une photo de la boîte (lot B).

À DÉVELOPPER (dossier, 5.3) : envoyer l'image à un modèle de vision, par une API compatible
OpenAI (POST <adresse>/chat/completions, avec httpx.post).
- Configuration : VISION_MODELE, VISION_BASE_URL, VISION_API_KEY ; à défaut d'adresse ou de
  clé, reprendre LLM_BASE_URL et LLM_API_KEY.
- Consigne stricte au modèle : uniquement le nom et le dosage, ou « ILLISIBLE ».
- La photo reste en mémoire : ne jamais l'écrire sur disque.
Vérifier : pytest tests/test_photo.py --runxfail
"""


def lire_nom(image: bytes):
    """Renvoie le nom lu, ou None (photo illisible, panne, modèle non configuré)."""
    return None
