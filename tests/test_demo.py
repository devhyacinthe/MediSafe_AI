"""Le scénario de démonstration (docs/scenario_demonstration.md), joué sur la VRAIE base.

Si une modification de app/donnees/base.json casse une étape de la soutenance, ce test échoue.
Sans LLM ni Atlas : identification locale, base lue dans le dépôt.
"""
import pytest

from app import conformite, moteur
from app.base import Base
from app.identification import identifier_saisie, trouver_produits
from app.profils import reconnaitre_allergie
from app.service import reponse


@pytest.fixture(scope="module")
def vraie():
    return Base("app/donnees/base.json")


def produit(nom, base):
    """Premier candidat proposé par le bot pour ce nom (ce que l'on confirme pendant la démo)."""
    trouves, _ = identifier_saisie(nom, base)
    assert trouves, f"« {nom} » n'est pas reconnu"
    return trouves[0]["candidats"][0]


@pytest.fixture
def profil(vraie):
    allergies = reconnaitre_allergie("anti-inflammatoires non stéroïdiens", vraie)
    assert allergies == ["anti inflammatoires non steroidiens"]
    return {"traitements": [produit("warfarine", vraie)["id"], produit("metoprolol", vraie)["id"]],
            "allergies": allergies, "conditions": {}}


def alertes(rapport):
    return [(a["regle"], a["type"], a["gravite"]) for a in rapport["alertes"]]


def test_regles_de_la_demo_validees(vraie):
    validees = {r["id"] for r in vraie.regles}
    assert {"R004", "R013", "R015", "R016"} <= validees


def test_profil(vraie):
    assert produit("warfarine", vraie)["nom"] == "Warfarine"
    assert produit("metoprolol", vraie)["nom"] == "Métoprolol"


def test_sc1_aspirine_contre_indiquee_avec_la_warfarine(vraie, profil):
    p = produit("aspirine", vraie)
    assert p["nom"] == "Acide acétylsalicylique"
    r = moteur.analyser(profil, p, vraie)
    assert alertes(r) == [("R015", "INTERACTION", "CONTRE_INDICATION")]
    assert "dose" in r["alertes"][0]["explication"]


def test_sc2_faute_de_frappe_et_allergie(vraie, profil):
    p = produit("ibuprofne", vraie)
    assert p["nom"] == "Ibuprofène"
    assert alertes(moteur.analyser(profil, p, vraie)) == [(None, "ALLERGIE", "CONTRE_INDICATION")]


def test_sc3_precaution(vraie, profil):
    r = moteur.analyser(profil, produit("abiraterone", vraie), vraie)
    assert alertes(r) == [("R004", "INTERACTION", "PRECAUTION")]


def test_scm1_deux_produits_avec_le_profil_et_entre_eux(vraie, profil):
    trouves, inconnus = identifier_saisie("aspirine, ibuprofène", vraie)
    assert inconnus == [] and len(trouves) == 2
    produits = [t["candidats"][0] for t in trouves]
    r = moteur.analyser_plusieurs(profil, produits, vraie)
    assert alertes(r) == [("R015", "INTERACTION", "CONTRE_INDICATION"),
                          (None, "ALLERGIE", "CONTRE_INDICATION"),
                          ("R016", "INTERACTION", "DECONSEILLEE")]
    texte = reponse(profil, produits, vraie, reformuler=lambda rapport: None)
    assert texte.startswith("🔴🔴🔴") and "🟠" in texte


def test_scm2_a_prendre_en_compte_entre_deux_produits(vraie, profil):
    trouves, _ = identifier_saisie("fer et acide acétohydroxamique", vraie)
    produits = [t["candidats"][0] for t in trouves]
    assert [p["nom"] for p in produits] == ["Fer", "Acide acétohydroxamique"]
    r = moteur.analyser_plusieurs(profil, produits, vraie)
    assert alertes(r) == [("R013", "INTERACTION", "A_PRENDRE_EN_COMPTE")]


def test_scp_photo_aspirine(vraie):
    lu = [{"nom": "Aspirine UPSA 500 mg", "principes_actifs": ["acide acétylsalicylique"]}]
    trouves, _ = trouver_produits(lu, vraie)
    assert trouves[0]["candidats"][0]["nom"] == "Acide acétylsalicylique"


def test_sc6_demande_de_prescription_refusee():
    assert conformite.est_demande_interdite("que dois-je prendre contre la fièvre ?")
