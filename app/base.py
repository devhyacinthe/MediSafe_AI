"""Chargement de la base médicamenteuse (lot A).

Le contenu est dans app/donnees/base.json, au format défini par app/donnees/schema_base.json
et app/contrats.py. Enrichir la base = modifier le JSON : aucun code à changer.
"""
import json
from datetime import date
from pathlib import Path

from app.contrats import PREFIXE_CLASSE
from app.validation import valider

FICHIER = Path(__file__).parent / "donnees" / "base.json"


class BaseInvalide(ValueError):
    pass


class Base:
    def __init__(self, chemin=FICHIER):
        d = json.loads(Path(chemin).read_text(encoding="utf-8"))
        if erreurs := valider(d):
            raise BaseInvalide(f"{chemin} : " + " ; ".join(erreurs[:5]))
        self.version = d["meta"]["version"]
        self.date = date.fromisoformat(d["meta"]["date_mise_a_jour"])
        self.sources = d["sources"]
        self.substances = {s["dci"]: s for s in d["substances"]}
        self.produits = {p["id"]: p for p in d["produits"]}
        # Seules les règles validées sont utilisées par le moteur.
        self.regles = [r for r in d["regles"] if r["statut"] == "VALIDEE"]

    def vise(self, element, dci):
        """Vrai si l'élément d'une règle (dci ou "classe:x") désigne cette substance."""
        if element.startswith(PREFIXE_CLASSE):
            return self.substances[dci]["classe"] == element[len(PREFIXE_CLASSE):]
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
