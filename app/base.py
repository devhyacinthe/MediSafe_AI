"""Chargement de la base médicamenteuse (lot A).

Le contenu est dans app/donnees/base.json, au format défini par app/donnees/schema_base.json
et app/contrats.py. Enrichir la base = modifier le JSON : aucun code à changer.
Si MONGODB_URI est renseigné, Base() lit la copie publiée sur Atlas (app/atlas.py).
"""
import json
import logging
from datetime import date
from pathlib import Path

from pymongo.errors import PyMongoError

from app import atlas
from app.contrats import PREFIXE_CLASSE
from app.validation import valider

FICHIER = Path(__file__).parent / "donnees" / "base.json"


class BaseInvalide(ValueError):
    pass


def charger(chemin=None):
    """Renvoie (contenu, origine). Un chemin explicite (tests) n'utilise jamais Atlas."""
    if chemin is None and (uri := atlas.adresse()):
        try:
            return atlas.lire(uri), "Atlas"
        except PyMongoError as e:      # Atlas injoignable : repli sur le fichier du dépôt
            logging.warning("Atlas indisponible, lecture de base.json. %s", atlas.motif(e))
    chemin = Path(chemin or FICHIER)
    return json.loads(chemin.read_text(encoding="utf-8")), str(chemin)


class Base:
    def __init__(self, chemin=None):
        d, origine = charger(chemin)
        if erreurs := valider(d):
            raise BaseInvalide(f"{origine} : " + " ; ".join(erreurs[:5]))
        self.version = d["meta"]["version"]
        logging.info("Base %s chargée depuis %s", self.version, origine)
        self.date = date.fromisoformat(d["meta"]["date_mise_a_jour"])
        self.sources = d["sources"]
        self.substances = {s["dci"]: s for s in d["substances"]}
        self.produits = {p["id"]: p for p in d["produits"]}
        # Seules les règles validées sont utilisées par le moteur.
        self.regles = [r for r in d["regles"] if r["statut"] == "VALIDEE"]

    def vise(self, element, dci):
        """Vrai si l'élément d'une règle (dci ou "classe:x") désigne cette substance."""
        if element.startswith(PREFIXE_CLASSE):
            return element[len(PREFIXE_CLASSE):] in self.substances[dci]["classes"]
        return element == dci

    def interactions(self, dci1, dci2):
        """Règles d'interaction entre deux substances, dans un sens ou dans l'autre."""
        return [r for r in self.regles if r["type"] == "INTERACTION" and (
            (self.vise(r["elements"][0], dci1) and self.vise(r["elements"][1], dci2))
            or (self.vise(r["elements"][0], dci2) and self.vise(r["elements"][1], dci1)))]

    def contre_indications(self, dci):
        return [r for r in self.regles
                if r["type"] == "CONTRE_INDICATION" and self.vise(r["element"], dci)]

    def source(self, cle):
        return self.sources[cle]["libelle"]
