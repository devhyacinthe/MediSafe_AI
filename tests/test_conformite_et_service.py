import pytest

from app import conformite
from app.moteur import analyser
from app.service import reponse


@pytest.mark.parametrize("texte", ["Vous pouvez le prendre sans danger.",
                                   "Arrêtez votre traitement.", "Prenez plutôt du Doliprane."])
def test_reponses_interdites_bloquees(base, patient, texte):
    assert conformite.controler(texte, analyser(patient, base.produits["P003"], base))


def test_demande_de_prescription_detectee():
    assert conformite.est_demande_interdite("Que dois-je prendre contre la fièvre ?")


def test_sans_llm_message_preetabli(base, patient):
    texte = reponse(patient, base.produits["P003"], base, reformuler=lambda r: None)
    assert "Association déconseillée" in texte and "pharmacien" in texte


def test_llm_non_conforme_remplace(base, patient):
    texte = reponse(patient, base.produits["P003"], base,
                    reformuler=lambda r: "Vous pouvez le prendre sans danger.")
    assert "sans danger" not in texte and "Association déconseillée" in texte


def test_llm_conforme_garde(base, patient):
    ok = "Ce mélange augmente le risque de saignement. Demandez l'avis d'un pharmacien."
    assert reponse(patient, base.produits["P003"], base, reformuler=lambda r: ok).startswith(ok)
