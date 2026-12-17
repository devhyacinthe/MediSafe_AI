from datetime import date

import pytest

from app.moteur import analyser

JOUR = date(2026, 12, 16)
VIDE = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": False}}

# Retirer @a_faire des tests une fois la fonction développée.
a_faire = pytest.mark.xfail(reason="lot C : à développer")


@a_faire
def test_ibuprofene_sous_warfarine(base, patient):
    r = analyser(patient, base.produits["P003"], base, JOUR)
    assert r["niveau"] == "DECONSEILLEE" and len(r["alertes"]) == 2
    assert all(a["source"] and a["regle"] for a in r["alertes"])   # chaque alerte est sourcée


@a_faire
def test_allergie(base, patient):
    r = analyser(patient, base.produits["P006"], base, JOUR)
    assert r["niveau"] == "CONTRE_INDICATION" and r["alertes"][0]["type"] == "ALLERGIE"


@a_faire
def test_plante(base, patient):
    assert analyser(patient, base.produits["P008"], base, JOUR)["niveau"] == "CONTRE_INDICATION"


@a_faire
def test_question_si_situation_inconnue(base):
    p = {"traitements": [], "allergies": [], "conditions": {}}
    assert analyser(p, base.produits["P003"], base, JOUR)["questions"]


@a_faire
def test_contre_indication_grossesse(base):
    p = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": True}}
    r = analyser(p, base.produits["P003"], base, JOUR)
    assert r["niveau"] == "CONTRE_INDICATION" and r["alertes"][0]["type"] == "CONTRE_INDICATION"


@a_faire
def test_regle_de_classe(base):
    """Ibuprofène + aspirine : règle « classe:ains + classe:ains »."""
    p = dict(VIDE, traitements=["P004"])
    r = analyser(p, base.produits["P003"], base, JOUR)
    assert any(a["type"] == "INTERACTION" for a in r["alertes"])


@a_faire
def test_duplication(base):
    r = analyser(dict(VIDE, traitements=["P003"]), base.produits["P003"], base, JOUR)
    assert [a["type"] for a in r["alertes"]] == ["DUPLICATION"]


def test_regle_brouillon_ignoree(base):
    assert all(r["statut"] == "VALIDEE" for r in base.regles)


def test_refus_si_non_documente(base, patient):
    r = analyser(patient, base.produits["P011"], base, JOUR)
    assert r["niveau"] == "INFORMATION_INSUFFISANTE"


@a_faire
def test_aucune_alerte(base):
    r = analyser(VIDE, base.produits["P005"], base, JOUR)
    assert r["niveau"] == "AUCUNE_DOCUMENTEE" and r["alertes"] == []


def test_base_perimee(base, patient):
    assert not analyser(patient, base.produits["P005"], base, date(2027, 3, 1))["base_a_jour"]
