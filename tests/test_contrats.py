"""Tests de contrat : ils garantissent que les lots restent compatibles entre eux."""
import copy
import json
from datetime import date
from pathlib import Path

import pytest

from app import contrats
from app.base import FICHIER, Base, BaseInvalide
from app.moteur import analyser
from app.validation import valider

JEU_TEST = Path(__file__).parent / "donnees_test.json"


def test_la_vraie_base_respecte_le_format():
    assert valider(json.loads(FICHIER.read_text(encoding="utf-8"))) == []


def test_le_jeu_de_test_respecte_le_format():
    assert valider(json.loads(JEU_TEST.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("casser, attendu", [
    (lambda d: d["produits"][0]["substances"].append("inconnue"), "substance inconnue"),
    (lambda d: d["regles"][0].update(gravite="GRAVE"), "gravité inconnue"),
    (lambda d: d["regles"][0].update(elements=["classe:xyz", "fer"]), "classe inconnue"),
    (lambda d: d["regles"][0].pop("source"), "champ obligatoire"),
    (lambda d: d["substances"].append(dict(d["substances"][0])), "dci en double"),
    (lambda d: d["substances"][0].pop("classes"), "classes"),
    (lambda d: d["substances"][0].update(classes=["autre"]), "doit figurer dans"),
    (lambda d: d["regles"][0].update(niveaux=[{"gravite": "PRECAUTION", "si": "forte dose"},
                                              {"gravite": "A_PRENDRE_EN_COMPTE", "si": "faible dose"}]),
     "la plus grave des niveaux"),
    (lambda d: d["regles"][0].update(page=0), "page"),
])
def test_erreurs_detectees(casser, attendu):
    d = json.loads(JEU_TEST.read_text(encoding="utf-8"))
    casser(d)
    assert any(attendu in e for e in valider(d))


def test_base_invalide_refusee(tmp_path):
    d = json.loads(JEU_TEST.read_text(encoding="utf-8"))
    d["regles"][0]["statut"] = "PEUT-ETRE"
    (tmp_path / "b.json").write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(BaseInvalide):
        Base(tmp_path / "b.json")


def test_rapport_respecte_le_format(base, patient):
    r = analyser(patient, base.produits["P003"], base, date(2026, 12, 16))
    assert set(r) == set(contrats.Rapport.__annotations__)
    assert set(r["produit"]) == {"id", "nom"}
    for a in r["alertes"]:
        assert set(a) == set(contrats.Alerte.__annotations__)
        assert a["type"] in contrats.TYPES_ALERTE and a["gravite"] in contrats.ORDRE
    assert r["niveau"] in contrats.ORDRE
    ordre = [contrats.ORDRE.index(a["gravite"]) for a in r["alertes"]]
    assert ordre == sorted(ordre)


def test_moteur_deterministe(base, patient):
    p = copy.deepcopy(patient)
    assert analyser(p, base.produits["P003"], base) == analyser(p, base.produits["P003"], base)


def test_regle_de_classe_par_classes_secondaires(tmp_path):
    """Format v2 : une règle « classe:x » vise toute substance qui a x dans « classes »."""
    d = json.loads(JEU_TEST.read_text(encoding="utf-8"))
    aspirine = next(s for s in d["substances"] if s["dci"] == "acide acetylsalicylique")
    aspirine["classes"].append("antiagregants plaquettaires")
    d["regles"].append({"id": "R099", "type": "INTERACTION", "gravite": "PRECAUTION",
                        "elements": ["warfarine", "classe:antiagregants plaquettaires"],
                        "niveaux": [{"gravite": "PRECAUTION", "si": "dose antiagrégante"},
                                    {"gravite": "A_PRENDRE_EN_COMPTE", "si": "autre dose"}],
                        "page": 3, "explication": "…", "conduite": "…", "source": "ANSM",
                        "statut": "VALIDEE"})
    assert valider(d) == []
    (tmp_path / "b.json").write_text(json.dumps(d), encoding="utf-8")
    base = Base(tmp_path / "b.json")
    assert any(r["id"] == "R099" for r in base.interactions("acide acetylsalicylique", "warfarine"))
