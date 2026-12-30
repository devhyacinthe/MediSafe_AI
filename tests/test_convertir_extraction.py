"""Conversion d'une extraction du Thésaurus (format du lot A) vers base.json (outils/convertir_extraction.py)."""
import importlib.util
import json
from pathlib import Path

import pytest

from app import validation
from app.validation import valider

RACINE = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("convertir", RACINE / "outils" / "convertir_extraction.py")
convertir_extraction = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(convertir_extraction)
convertir = convertir_extraction.convertir

JEU_TEST = json.loads((RACINE / "tests" / "donnees_test.json").read_text(encoding="utf-8"))

EXTRACTION = {
    "meta": {"titre": "test"},
    "sources": {"ANSM": {"libelle": "ANSM, Thésaurus", "url": "https://ansm.sante.fr/"}},
    "substances": [
        {"dci": "acide_fusidique", "nom": "Acide fusidique", "classe": None, "documentee": True},
        {"dci": "simvastatine", "nom": "Simvastatine", "classe": "statines", "documentee": True},
        {"dci": "grazoprevir", "nom": "Grazoprévir", "classe": None, "documentee": True},
        {"dci": "elbasvir", "nom": "Elbasvir", "classe": None, "documentee": True},
        {"dci": "warfarine", "nom": "Warfarine", "classe": "antivitamines_k", "documentee": True},
    ],
    "regles": [
        {"id": "R1001", "page": "page_121.jpg", "type": "CONTRE_INDICATION",
         "elements": ["substance:acide_fusidique", "classe:statines"], "gravite": "CONTRE_INDICATION",
         "explication": "Risque de rhabdomyolyse.", "conduite": "Contre-indication.",
         "source": "ANSM", "statut": "BROUILLON"},
        {"id": "R1002", "page": "page_122.jpg", "type": "INTERACTION",
         "elements": ["substance:warfarine", "substance:simvastatine"], "gravite": "PRECAUTION_EMPLOI",
         "explication": "Augmentation du risque hémorragique.",
         "conduite": "Contrôle de l'INR, adaptation de la posologie à 10 mg/j.",
         "condition": "ASDEC_x_PE_autres", "source": "ANSM", "statut": "BROUILLON"},
        {"id": "R1003", "page": "page_124.jpg", "type": "CONTRE_INDICATION",
         "elements": ["classe:statines", "substance:grazoprevir", "substance:elbasvir"],
         "gravite": "CONTRE_INDICATION", "explication": "Augmentation des concentrations.",
         "conduite": "Contre-indication.", "source": "ANSM", "statut": "BROUILLON"},
        {"id": "R1004", "page": "page_125.jpg", "type": "INTERACTION",
         "elements": ["classe:classe_sans_membre", "substance:warfarine"], "gravite": "DECONSEILLEE",
         "explication": "x", "conduite": "y", "source": "ANSM", "statut": "BROUILLON"},
        {"id": "R1005", "page": "page_126.jpg", "type": "INTERACTION",
         "elements": ["substance:lercanidipine", "substance:simvastatine"], "gravite": "A_PRENDRE_EN_COMPTE",
         "explication": "Risque majoré.", "conduite": "z", "source": "ANSM", "statut": "BROUILLON"},
    ],
}


@pytest.fixture
def resultat():
    return convertir(EXTRACTION, JEU_TEST)


def test_base_obtenue_conforme(resultat):
    base, _, _ = resultat
    assert valider(base) == []


def test_base_existante_conservee(resultat):
    base, _, _ = resultat
    anciennes = {r["id"]: r for r in JEU_TEST["regles"]}
    gardees = {r["id"]: r for r in base["regles"] if r["id"] in anciennes}
    assert gardees == anciennes                               # statuts VALIDEE compris
    assert JEU_TEST["regles"] == json.loads((RACINE / "tests" / "donnees_test.json")
                                            .read_text(encoding="utf-8"))["regles"]   # non modifié


def test_cles_gravites_pages_normalisees(resultat):
    base, _, _ = resultat
    r = next(r for r in base["regles"] if r["id"] == "R1001")
    assert r["type"] == "INTERACTION" and r["gravite"] == "CONTRE_INDICATION"
    assert r["elements"] == ["acide fusidique", "classe:statines"] and r["page"] == 121
    assert next(r for r in base["regles"] if r["id"] == "R1002")["gravite"] == "PRECAUTION"
    assert all(r["statut"] == "BROUILLON" for r in base["regles"] if r["id"].startswith("R1"))


def test_conduite_pour_le_patient_sans_dose(resultat):
    base, _, _ = resultat
    r = next(r for r in base["regles"] if r["id"] == "R1002")
    assert "mg" not in r["conduite"] and "médecin" in r["conduite"]
    assert "page 122" in r["explication"]                     # gravité nuancée : renvoi à la page


def test_regle_a_trois_elements_en_deux_paires(resultat):
    base, _, _ = resultat
    paires = [r["elements"] for r in base["regles"] if r["explication"] == "Augmentation des concentrations."]
    assert paires == [["classe:statines", "grazoprevir"], ["classe:statines", "elbasvir"]]


def test_classe_sans_substance_ecartee(resultat):
    base, ecartees, _ = resultat
    assert "R1004" not in {r["id"] for r in base["regles"]}
    assert [r["id"] for r, _ in ecartees] == ["R1004"]


def test_substance_citee_seulement_dans_une_regle_ajoutee(resultat):
    base, _, _ = resultat
    sub = next(s for s in base["substances"] if s["dci"] == "lercanidipine")
    assert sub["classes"] == ["lercanidipine"]
    assert any(p["substances"] == ["lercanidipine"] for p in base["produits"])


def test_classe_ajoutee_a_une_substance_existante(resultat):
    base, _, _ = resultat
    warfarine = next(s for s in base["substances"] if s["dci"] == "warfarine")
    assert "antivitamines k" in warfarine["classes"]


def test_relancer_ne_cree_pas_de_doublon(resultat):
    base, _, _ = resultat
    encore, _, doublons = convertir(EXTRACTION, base)
    assert encore["regles"] == base["regles"] and encore["produits"] == base["produits"]
    assert doublons == len([r for r in base["regles"] if r["id"].startswith("R1")])


def test_vraie_base_deja_convertie():
    """base.json contient déjà toute l'extraction du lot A."""
    extraction = convertir_extraction.lire_extraction(RACINE / "app" / "donnees" / "extraction_thesaurus.json")
    base = json.loads((RACINE / "app" / "donnees" / "base.json").read_text(encoding="utf-8"))
    encore, _, _ = convertir(extraction, base)
    assert encore["regles"] == base["regles"]


def test_json_colle_message_clair(tmp_path, capsys):
    fichier = tmp_path / "base.json"
    fichier.write_text('{"a": 1}\n{"b": 2}\n', encoding="utf-8")
    assert validation.main(fichier) == 1
    assert "plusieurs objets JSON" in capsys.readouterr().out
