import pytest

from app import conformite, moteur
from app.service import reponse

# Rapport d'exemple (dossier, 4.4.2) : ces tests ne dépendent pas du lot C.
RAPPORT = {
    "produit": {"id": "P003", "nom": "Ibuprofène 400 mg"}, "niveau": "DECONSEILLEE",
    "alertes": [{"regle": "R001", "type": "INTERACTION", "gravite": "DECONSEILLEE",
                 "titre": "Ibuprofène 400 mg + Coumadine 5 mg",
                 "explication": "Risque de saignement augmenté.",
                 "conduite": "Demander l'avis d'un médecin ou d'un pharmacien.",
                 "source": "ANSM, Thésaurus des interactions médicamenteuses"}],
    "questions": [], "version_base": "test-1", "base_a_jour": True}


@pytest.fixture(autouse=True)
def moteur_fige(monkeypatch):
    monkeypatch.setattr(moteur, "analyser", lambda *a, **k: RAPPORT)


@pytest.mark.parametrize("texte", ["Vous pouvez le prendre sans danger.",
                                   "Arrêtez votre traitement.", "Prenez plutôt du Doliprane."])
def test_reponses_interdites_bloquees(texte):
    assert conformite.controler(texte, RAPPORT)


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
    texte = reponse(patient, base.produits["P003"], base, reformuler=lambda r: ok)
    assert f"En clair :\n{ok}" in texte


@pytest.mark.parametrize("message", ["quelle dose de doliprane", "par quoi remplacer mon advil",
                                     "puis-je arrêter ma warfarine", "est-ce que j ai le palu"])
def test_autres_demandes_interdites(message):
    assert conformite.est_demande_interdite(message)


@pytest.mark.parametrize("message", ["ibuprofene", "Doliprane 1000 mg", "spasfon", "mal de tête"])
def test_noms_de_produits_acceptes(message):
    assert not conformite.est_demande_interdite(message)


@pytest.mark.parametrize("texte", [
    "Ne le prenez pas sans l'avis de votre médecin ou de votre pharmacien.",
    "Ne prenez pas ce produit avant d'avoir demandé à un pharmacien."])
def test_mise_en_garde_acceptee(texte):
    assert conformite.controler(texte, RAPPORT) == []


def test_alerte_orange_sans_orientation_refusee():
    assert conformite.controler("Ce mélange augmente le risque de saignement.", RAPPORT)
