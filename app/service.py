"""Enchaînement : moteur -> LLM -> filtre -> repli. Utilisé par le bot et les tests."""
from app import conformite, llm, messages, moteur


def rapport(profil, produit, base):
    """Un produit, ou une liste de produits vérifiés ensemble et entre eux."""
    if isinstance(produit, list):
        return moteur.analyser_plusieurs(profil, produit, base)
    return moteur.analyser(profil, produit, base)


def reponse(profil, produit, base, reformuler=llm.reformuler):
    r = rapport(profil, produit, base)
    texte = reformuler(r)
    if texte is None or conformite.controler(texte, r):
        corps = messages.message_preetabli(r)            # repli sûr
    else:
        corps = messages.message_avec_llm(r, texte)      # alertes colorées + explication
    return f"{corps}\n\n{messages.pied(r)}"[:4000]       # limite Telegram : 4096
