"""Mesure du temps de réponse (scénario SC-9, lot F).

Usage : python -m app.chrono [nombre]          (défaut : 20 vérifications)

Rejoue des vérifications avec la vraie base (Atlas ou base.json) et le vrai LLM s'il est
configuré dans .env, sans Telegram. Chaque vérification doit prendre moins de 10 secondes.
Le délai d'envoi par Telegram et la lecture des photos s'ajoutent : les mesurer à la main.
"""
import sys
import time
from itertools import cycle, islice

from app.base import Base
from app.identification import identifier
from app.service import reponse

LIMITE = 10.0


def profil_de_demo(base):
    """Profil du dossier : warfarine et metformine, allergie aux pénicillines."""
    traitements = [p["id"] for p in base.produits.values()
                   if {"warfarine", "metformine"} & set(p["substances"])]
    return {"traitements": traitements[:2], "allergies": ["penicillines"],
            "conditions": {"GROSSESSE": False}}


def saisies(base, nombre):
    noms = [n for p in base.produits.values() for n in (p["nom"], *p["synonymes"][:1])]
    return list(islice(cycle(noms), nombre))


def main(nombre=20):
    base = Base()
    if not base.produits:
        print("La base est vide : rien à mesurer. Attendre les données du lot A.")
        return 1
    profil, temps = profil_de_demo(base), []
    for saisie in saisies(base, nombre):
        debut = time.perf_counter()
        candidats = identifier(saisie, base)
        if candidats:
            reponse(profil, candidats[0], base)
        duree = time.perf_counter() - debut
        temps.append(duree)
        etat = "OK " if duree < LIMITE else "LENT"
        print(f"{etat} {duree:6.2f} s  {saisie}" + ("" if candidats else "  (non reconnu)"))
    lents = sum(t >= LIMITE for t in temps)
    print(f"\n{len(temps)} vérifications : moyenne {sum(temps) / len(temps):.2f} s, "
          f"maximum {max(temps):.2f} s.")
    print("SC-9 réussi." if not lents else f"SC-9 échoué : {lents} au-delà de {LIMITE:.0f} s.")
    return 1 if lents else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 20))
