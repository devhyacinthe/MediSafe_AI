"""Vérifie qu'un fichier de base respecte le contrat (lot A).

Usage : python -m app.validation [chemin]      (défaut : app/donnees/base.json)
Sert de « back-office léger » : on édite le JSON, puis on lance ce contrôle avant de
fusionner. Le moteur ne charge jamais une base invalide.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

from app.contrats import (
    CONDITIONS,
    GRAVITES_REGLE,
    PREFIXE_CLASSE,
    STATUTS,
    TYPES_SUBSTANCE,
)

CLE = re.compile(r"^[a-z0-9]+( [a-z0-9]+)*$")
CHAMPS_REGLE = ["id", "type", "gravite", "explication", "conduite", "source", "statut"]


def valider(d):
    """Renvoie la liste des erreurs (vide si la base est conforme)."""
    err = []

    def exige(objet, champs, ou):
        for c in champs:
            if c not in objet or objet[c] in ("", None):
                err.append(f"{ou} : champ obligatoire manquant « {c} »")

    for section in ("meta", "sources", "substances", "produits", "regles"):
        if section not in d:
            return [f"section manquante : {section}"]
    exige(d["meta"], ["version", "date_mise_a_jour"], "meta")
    try:
        date.fromisoformat(d["meta"].get("date_mise_a_jour", ""))
    except ValueError:
        err.append("meta : date_mise_a_jour doit être au format AAAA-MM-JJ")
    for cle, s in d["sources"].items():
        exige(s, ["libelle"], f"source {cle}")

    dcis, classes = set(), set()
    for s in d["substances"]:
        ou = f"substance {s.get('dci', '?')}"
        exige(s, ["dci", "nom", "classe", "type"], ou)
        if not isinstance(s.get("documentee"), bool):
            err.append(f"{ou} : « documentee » doit valoir true ou false")
        liste = s.get("classes")
        if not isinstance(liste, list) or not liste:
            err.append(f"{ou} : « classes » doit être une liste non vide")
            liste = []
        elif len(set(liste)) != len(liste):
            err.append(f"{ou} : classe en double dans « classes »")
        elif s.get("classe") not in liste:
            err.append(f"{ou} : « classe » doit figurer dans « classes »")
        if not all(isinstance(c, str) and CLE.match(c)
                   for c in [s.get("dci", ""), s.get("classe", ""), *liste]):
            err.append(f"{ou} : dci et classes en minuscules, sans accents")
        if s.get("type") not in TYPES_SUBSTANCE:
            err.append(f"{ou} : type inconnu {s.get('type')}")
        if s.get("dci") in dcis:
            err.append(f"{ou} : dci en double")
        dcis.add(s.get("dci"))
        classes.update([s.get("classe"), *liste])

    ids = set()
    for p in d["produits"]:
        ou = f"produit {p.get('id', '?')}"
        exige(p, ["id", "nom", "substances"], ou)
        if not re.match(r"^P\d{3,}$", p.get("id", "")):
            err.append(f"{ou} : id au format P001")
        if p.get("id") in ids:
            err.append(f"{ou} : id en double")
        ids.add(p.get("id"))
        if not isinstance(p.get("synonymes"), list):
            err.append(f"{ou} : « synonymes » doit être une liste (éventuellement vide)")
        for dci in p.get("substances", []):
            if dci not in dcis:
                err.append(f"{ou} : substance inconnue « {dci} »")

    def element_ok(e, ou):
        if e.startswith(PREFIXE_CLASSE):
            if e[len(PREFIXE_CLASSE):] not in classes:
                err.append(f"{ou} : classe inconnue « {e} »")
        elif e not in dcis:
            err.append(f"{ou} : substance inconnue « {e} »")

    def niveaux_ok(r, ou):
        n = r["niveaux"]
        if not isinstance(n, list) or len(n) < 2:
            err.append(f"{ou} : « niveaux » doit contenir au moins 2 niveaux")
            return
        for x in n:
            if not isinstance(x, dict) or x.get("gravite") not in GRAVITES_REGLE or not x.get("si"):
                err.append(f"{ou} : chaque niveau a une gravité connue et une condition « si »")
                return
        plus_grave = min((x["gravite"] for x in n), key=GRAVITES_REGLE.index)
        if r.get("gravite") != plus_grave:
            err.append(f"{ou} : « gravite » doit être la plus grave des niveaux ({plus_grave})")

    rids = set()
    for r in d["regles"]:
        ou = f"règle {r.get('id', '?')}"
        exige(r, CHAMPS_REGLE, ou)
        if r.get("id") in rids:
            err.append(f"{ou} : id en double")
        rids.add(r.get("id"))
        if r.get("gravite") not in GRAVITES_REGLE:
            err.append(f"{ou} : gravité inconnue {r.get('gravite')}")
        if r.get("statut") not in STATUTS:
            err.append(f"{ou} : statut inconnu {r.get('statut')}")
        if r.get("source") not in d["sources"]:
            err.append(f"{ou} : source inconnue {r.get('source')}")
        if r.get("type") == "INTERACTION":
            el = r.get("elements")
            if not isinstance(el, list) or len(el) != 2:
                err.append(f"{ou} : « elements » doit contenir exactement 2 éléments")
            else:
                for e in el:
                    element_ok(e, ou)
            if "page" in r and not (isinstance(r["page"], int) and r["page"] >= 1):
                err.append(f"{ou} : « page » doit être un entier positif")
            if "niveaux" in r:
                niveaux_ok(r, ou)
        elif r.get("type") == "CONTRE_INDICATION":
            exige(r, ["element", "condition"], ou)
            element_ok(r.get("element", ""), ou)
            if r.get("condition") not in CONDITIONS:
                err.append(f"{ou} : condition inconnue {r.get('condition')}")
        else:
            err.append(f"{ou} : type inconnu {r.get('type')}")
    return err


def main(chemin=None):
    chemin = Path(chemin or Path(__file__).parent / "donnees" / "base.json")
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"ERREUR {chemin} n'est pas un JSON valide (ligne {e.lineno}, colonne {e.colno}) : {e.msg}.")
        if e.msg == "Extra data":
            print("       Le fichier contient plusieurs objets JSON à la suite : n'en garder qu'un. "
                  "Une extraction du Thésaurus s'ajoute avec outils/convertir_extraction.py.")
        return 1
    erreurs = valider(contenu)
    for e in erreurs:
        print("ERREUR", e)
    print(f"{chemin} : {'conforme' if not erreurs else f'{len(erreurs)} erreur(s)'}")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
