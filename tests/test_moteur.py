from datetime import date

from app.contrats import ORDRE
from app.moteur import analyser

JOUR = date(2026, 12, 16)
VIDE = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": False}}


def test_ibuprofene_sous_warfarine(base, patient):
    r = analyser(patient, base.produits["P003"], base, JOUR)
    assert r["niveau"] == "DECONSEILLEE" and len(r["alertes"]) == 2
    assert all(a["source"] and a["regle"] for a in r["alertes"])   # chaque alerte est sourcée


def test_allergie(base, patient):
    r = analyser(patient, base.produits["P006"], base, JOUR)
    assert r["niveau"] == "CONTRE_INDICATION" and r["alertes"][0]["type"] == "ALLERGIE"


def test_plante(base, patient):
    assert analyser(patient, base.produits["P008"], base, JOUR)["niveau"] == "CONTRE_INDICATION"


def test_question_si_situation_inconnue(base):
    p = {"traitements": [], "allergies": [], "conditions": {}}
    assert analyser(p, base.produits["P003"], base, JOUR)["questions"]


def test_contre_indication_grossesse(base):
    p = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": True}}
    r = analyser(p, base.produits["P003"], base, JOUR)
    assert r["niveau"] == "CONTRE_INDICATION" and r["alertes"][0]["type"] == "CONTRE_INDICATION"


def test_regle_de_classe(base):
    """Ibuprofène + aspirine : règle « classe:ains + classe:ains »."""
    p = dict(VIDE, traitements=["P004"])
    r = analyser(p, base.produits["P003"], base, JOUR)
    assert any(a["type"] == "INTERACTION" for a in r["alertes"])


def test_duplication(base):
    r = analyser(dict(VIDE, traitements=["P003"]), base.produits["P003"], base, JOUR)
    assert [a["type"] for a in r["alertes"]] == ["DUPLICATION"]


def test_regle_brouillon_ignoree(base):
    assert all(r["statut"] == "VALIDEE" for r in base.regles)


def test_refus_si_non_documente(base, patient):
    r = analyser(patient, base.produits["P011"], base, JOUR)
    assert r["niveau"] == "INFORMATION_INSUFFISANTE"


def test_aucune_alerte(base):
    r = analyser(VIDE, base.produits["P005"], base, JOUR)
    assert r["niveau"] == "AUCUNE_DOCUMENTEE" and r["alertes"] == []


def test_base_perimee(base, patient):
    assert not analyser(patient, base.produits["P005"], base, date(2027, 3, 1))["base_a_jour"]


# ---- Format v2 et propriétés du rapport -------------------------------------------------

def test_allergie_a_une_classe_secondaire(base):
    """Format v2 : l'allergie peut viser n'importe quelle classe de « classes »."""
    base.substances["warfarine"]["classes"].append("anticoagulants oraux")
    p = dict(VIDE, allergies=["anticoagulants oraux"])
    r = analyser(p, base.produits["P001"], base, JOUR)
    assert r["niveau"] == "CONTRE_INDICATION"
    assert [a["type"] for a in r["alertes"]] == ["ALLERGIE"]


def test_une_seule_alerte_par_allergie(base):
    """« ains » est à la fois classe et élément de classes : une seule alerte."""
    r = analyser(dict(VIDE, allergies=["ains"]), base.produits["P003"], base, JOUR)
    assert [a["type"] for a in r["alertes"]] == ["ALLERGIE"]


def test_regle_a_niveaux(base):
    """Une règle à « niveaux » garde la gravité la plus grave et cite chaque condition."""
    regle = next(r for r in base.regles if r["id"] == "R002")
    regle["niveaux"] = [{"gravite": "CONTRE_INDICATION", "si": "dose anti-inflammatoire"},
                        {"gravite": "A_PRENDRE_EN_COMPTE", "si": "dose antiagrégante"}]
    r = analyser(dict(VIDE, traitements=["P001"]), base.produits["P004"], base, JOUR)
    alerte = next(a for a in r["alertes"] if a["regle"] == "R002")
    assert alerte["gravite"] == r["niveau"] == "CONTRE_INDICATION"
    assert alerte["explication"].startswith(regle["explication"])
    assert "contre-indiquée si dose anti-inflammatoire" in alerte["explication"]
    assert "à prendre en compte si dose antiagrégante" in alerte["explication"]


def test_regle_sans_niveaux_inchangee(base, patient):
    r = analyser(patient, base.produits["P003"], base, JOUR)
    regle = next(x for x in base.regles if x["id"] == "R001")
    assert next(a for a in r["alertes"] if a["regle"] == "R001")["explication"] == regle["explication"]


def test_alertes_triees_de_la_plus_grave(base, patient):
    p = dict(patient, conditions={"GROSSESSE": True})
    r = analyser(p, base.produits["P003"], base, JOUR)
    rangs = [ORDRE.index(a["gravite"]) for a in r["alertes"]]
    assert rangs == sorted(rangs) and len(rangs) == 3
    assert r["niveau"] == r["alertes"][0]["gravite"]


def test_contre_indication_sourcee(base):
    p = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": True}}
    alerte = analyser(p, base.produits["P003"], base, JOUR)["alertes"][0]
    assert alerte["regle"] == "R008" and alerte["source"] == base.source("RCP")


def test_pas_de_question_si_situation_renseignee(base):
    p = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": False}}
    assert analyser(p, base.produits["P003"], base, JOUR)["questions"] == []


def test_question_posee_une_seule_fois(base):
    """Aspirine : deux contre-indications, grossesse et moins de 15 ans ; chaque question une fois."""
    p = {"traitements": [], "allergies": [], "conditions": {}}
    questions = analyser(p, base.produits["P004"], base, JOUR)["questions"]
    assert len(questions) == len(set(questions)) == 2


def test_regle_brouillon_sans_effet(base):
    """R012 (fer + antipaludiques) est en BROUILLON : aucune alerte."""
    r = analyser(dict(VIDE, traitements=["P007"]), base.produits["P010"], base, JOUR)
    assert r["niveau"] == "AUCUNE_DOCUMENTEE"


def test_traitement_inconnu_ignore(base):
    r = analyser(dict(VIDE, traitements=["P999"]), base.produits["P005"], base, JOUR)
    assert r["niveau"] == "AUCUNE_DOCUMENTEE"


def test_deterministe(base, patient):
    assert analyser(patient, base.produits["P003"], base, JOUR) == \
        analyser(patient, base.produits["P003"], base, JOUR)
