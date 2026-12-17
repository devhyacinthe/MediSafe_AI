"""Atlas : conversion, écarts et repli. Aucune connexion réelle n'est nécessaire."""
import copy
import json
from pathlib import Path

import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app import atlas
from app import base as module_base
from app.base import Base, BaseInvalide
from app.validation import valider

JEU = json.loads((Path(__file__).parent / "donnees_test.json").read_text(encoding="utf-8"))


@pytest.fixture
def atlas_configure(monkeypatch):
    monkeypatch.setattr(atlas, "adresse", lambda: "mongodb://exemple.invalid")


def test_aller_retour_sans_perte():
    relu = atlas.depuis_collections(atlas.vers_collections(JEU))
    assert valider(relu) == [] and atlas.ecarts(JEU, relu) == []


def test_ecarts():
    d = copy.deepcopy(JEU)
    d["produits"].append({**d["produits"][0], "id": "P900"})
    retire = d["regles"].pop()["id"]
    d["meta"]["version"] = "test-2"
    assert atlas.ecarts(JEU, d) == ["~ meta meta", "+ produits P900", f"- regles {retire}"]


def test_base_lue_sur_atlas(monkeypatch, atlas_configure):
    monkeypatch.setattr(atlas, "lire", lambda uri: JEU)
    assert Base().version == "test-1"


def test_repli_si_atlas_injoignable(monkeypatch, atlas_configure):
    def panne(uri):
        raise ServerSelectionTimeoutError("hors ligne")
    monkeypatch.setattr(atlas, "lire", panne)
    local = json.loads(module_base.FICHIER.read_text(encoding="utf-8"))
    assert Base().version == local["meta"]["version"]


def test_atlas_vide_refuse(monkeypatch, atlas_configure):
    vide = atlas.depuis_collections({s: [] for s in atlas.SECTIONS})
    monkeypatch.setattr(atlas, "lire", lambda uri: vide)
    with pytest.raises(BaseInvalide, match="Atlas"):
        Base()


def test_base_non_conforme_jamais_publiee(monkeypatch, tmp_path, atlas_configure):
    d = copy.deepcopy(JEU)
    d["regles"][0]["source"] = "INCONNUE"
    (tmp_path / "b.json").write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(atlas, "FICHIER", tmp_path / "b.json")
    monkeypatch.setattr(atlas, "lire", lambda uri: pytest.fail("connexion interdite"))
    monkeypatch.setattr(atlas, "ecrire", lambda uri, d: pytest.fail("écriture interdite"))
    assert atlas.main("publier") == 1
