"""Reformulation par le LLM (lot D) : aucun appel réseau réel, httpx est simulé."""
import json

import httpx
import pytest

from app import llm

RAPPORT = {"produit": {"id": "P003", "nom": "Ibuprofène 400 mg"}, "niveau": "DECONSEILLEE",
           "alertes": [], "questions": [], "version_base": "test-1", "base_a_jour": True}


class Appels(list):
    """Liste des appels, avec la réponse que renverra le prochain."""


class Reponse:
    def __init__(self, contenu=None, statut=200):
        self.contenu, self.statut = contenu, statut

    def raise_for_status(self):
        if self.statut != 200:
            requete = httpx.Request("POST", "https://exemple.invalid")
            raise httpx.HTTPStatusError("erreur", request=requete,
                                        response=httpx.Response(self.statut, request=requete))

    def json(self):
        return {"choices": [{"message": {"content": self.contenu}}]}


@pytest.fixture
def appels(monkeypatch):
    """Enregistre les appels à httpx.post ; réponse par défaut : un texte simple."""
    vus = Appels()
    monkeypatch.setenv("LLM_API_KEY", "cle-test")

    def post(url, **options):
        vus.append((url, options))
        return vus.reponse
    vus.reponse = Reponse("  Texte reformulé.  ")
    monkeypatch.setattr(httpx, "post", post)
    return vus


def test_sans_cle_aucun_appel(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: pytest.fail("appel réseau sans clé"))
    assert llm.reformuler(RAPPORT) is None


def test_texte_du_llm_renvoye(appels):
    assert llm.reformuler(RAPPORT) == "Texte reformulé."
    url, options = appels[0]
    assert url == "https://api.groq.com/openai/v1/chat/completions"
    assert options["timeout"] == 8
    assert options["json"]["model"] == "openai/gpt-oss-120b"


def test_configuration_lue_dans_env(appels, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://autre.invalid/v1/")
    monkeypatch.setenv("LLM_MODELE", "autre-modele")
    llm.reformuler(RAPPORT)
    url, options = appels[0]
    assert url == "https://autre.invalid/v1/chat/completions"
    assert options["json"]["model"] == "autre-modele"


def test_seul_le_rapport_est_envoye(appels):
    """RM-12 : le message contient l'instruction système et le rapport, rien d'autre."""
    llm.reformuler(RAPPORT)
    messages = appels[0][1]["json"]["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == llm.INSTRUCTION_SYSTEME
    assert json.loads(messages[1]["content"].split("\n", 1)[1]) == RAPPORT


def test_instruction_interdit_de_decider():
    for interdit in ("sans en ajouter", "Ne prescris rien", "Ne propose aucun autre",
                     "Ne pose aucun diagnostic", "médecin ou d'un pharmacien"):
        assert interdit in llm.INSTRUCTION_SYSTEME


@pytest.mark.parametrize("panne", [
    Reponse(statut=429), Reponse(statut=500), Reponse(contenu=""), Reponse(contenu=None)])
def test_panne_ou_reponse_vide_renvoie_none(appels, panne):
    appels.reponse = panne
    assert llm.reformuler(RAPPORT) is None


def test_delai_depasse_renvoie_none(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "cle-test")

    def trop_long(*a, **k):
        raise httpx.ReadTimeout("délai dépassé")
    monkeypatch.setattr(httpx, "post", trop_long)
    assert llm.reformuler(RAPPORT) is None
