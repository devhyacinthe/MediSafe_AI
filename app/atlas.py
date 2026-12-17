"""Publication de la base médicamenteuse sur MongoDB Atlas, et lecture par le bot.

app/donnees/base.json reste le seul fichier que l'on édite ; Atlas en est la copie publiée.
Une collection par section (meta, sources, substances, produits, regles).

Usage : python -m app.atlas comparer    (montre les écarts, n'écrit rien)
        python -m app.atlas publier     (valide base.json, puis remplace le contenu d'Atlas)
"""
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import ConfigurationError, PyMongoError
from pymongo.read_concern import ReadConcern

from app.validation import valider

FICHIER = Path(__file__).parent / "donnees" / "base.json"
NOM_BASE = "medisafe"
CLES = {"substances": "dci", "produits": "id", "regles": "id"}   # champ repris comme _id
SECTIONS = ["meta", "sources", *CLES]


def adresse():
    """Adresse de connexion (MONGODB_URI, dans .env), ou None si Atlas n'est pas configuré."""
    load_dotenv()
    return os.getenv("MONGODB_URI") or None


def motif(erreur):
    """Cause d'une panne, sans risquer d'afficher un morceau de l'adresse (mot de passe)."""
    if isinstance(erreur, ConfigurationError):
        return f"{type(erreur).__name__} : vérifiez MONGODB_URI"
    return f"{type(erreur).__name__} : {str(erreur)[:200]}"


# ---- Conversion entre le format du chapitre 4 et les collections ------------------------
def vers_collections(d):
    cols = {"meta": [{"_id": "meta", **d["meta"]}],
            "sources": [{"_id": code, **s} for code, s in d["sources"].items()]}
    for section, cle in CLES.items():
        cols[section] = [{"_id": x[cle], **x} for x in d[section]]
    return cols


def depuis_collections(cols):
    def sans_id(x):
        return {k: v for k, v in x.items() if k != "_id"}
    # Tri par _id : l'ordre est toujours le même, le moteur reste déterministe.
    tri = {s: sorted(cols[s], key=lambda x: str(x["_id"])) for s in SECTIONS}
    return {"meta": sans_id(tri["meta"][0]) if tri["meta"] else {},
            "sources": {x["_id"]: sans_id(x) for x in tri["sources"]},
            **{s: [sans_id(x) for x in tri[s]] for s in CLES}}


# ---- Accès à Atlas ----------------------------------------------------------------------
@contextmanager
def transaction(uri, lecture="local"):
    """Tout ou rien : le bot ne peut jamais lire une base à moitié publiée."""
    with MongoClient(uri, serverSelectionTimeoutMS=8000) as client:
        with client.start_session() as session:
            with session.start_transaction(read_concern=ReadConcern(lecture)):
                yield client[NOM_BASE], session


def lire(uri):
    """Renvoie la base publiée, au même format que base.json."""
    with transaction(uri, lecture="snapshot") as (bdd, session):
        return depuis_collections({s: list(bdd[s].find(session=session)) for s in SECTIONS})


def ecrire(uri, d):
    """Remplace tout le contenu : un élément retiré de base.json disparaît aussi d'Atlas."""
    with transaction(uri) as (bdd, session):
        for section, documents in vers_collections(d).items():
            bdd[section].delete_many({}, session=session)
            if documents:
                bdd[section].insert_many(documents, session=session)


def ecarts(avant, apres):
    """Lignes « + ajouté, - retiré, ~ modifié » entre deux versions de la base."""
    lignes = []
    a, b = vers_collections(avant), vers_collections(apres)
    for s in SECTIONS:
        x, y = ({d["_id"]: d for d in c[s]} for c in (a, b))
        lignes += [f"+ {s} {i}" for i in y if i not in x]
        lignes += [f"- {s} {i}" for i in x if i not in y]
        lignes += [f"~ {s} {i}" for i in y if i in x and x[i] != y[i]]
    return lignes


def main(action=None):
    if action not in ("comparer", "publier"):
        print(__doc__)
        return 2
    d = json.loads(FICHIER.read_text(encoding="utf-8"))
    if erreurs := valider(d):
        print("\n".join(f"ERREUR {e}" for e in erreurs))
        print("base.json n'est pas conforme : rien n'a été publié.")
        return 1
    if not (uri := adresse()):
        print("MONGODB_URI est vide : voir docs/base_atlas.md.")
        return 1
    try:
        lignes = ecarts(lire(uri), d)
        print("\n".join(lignes) or "Atlas est déjà identique à base.json.")
        if action == "publier" and lignes:
            ecrire(uri, d)
            print(f"Publié : version {d['meta']['version']}, {len(d['produits'])} produits, "
                  f"{len(d['regles'])} règles.")
    except PyMongoError as e:
        print(f"Échec, Atlas n'a pas été modifié. {motif(e)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
