"""Enchaînement : moteur -> LLM -> filtre -> repli. Utilisé par le bot et les tests."""
from app import conformite, llm, messages, moteur


def reponse(profil, produit, base, reformuler=llm.reformuler):
    rapport = moteur.analyser(profil, produit, base)
    texte = reformuler(rapport)
    if texte is None or conformite.controler(texte, rapport):
        corps = messages.message_preetabli(rapport)            # repli sûr
    else:
        corps = messages.message_avec_llm(rapport, texte)      # alertes colorées + explication
    return f"{corps}\n\n{messages.pied(rapport)}"[:4000]       # limite Telegram : 4096
