import json
from types import SimpleNamespace

from app.identification import identifier


def test_nom_exact(base, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert identifier("Ibuprofène 400", base)[0]["id"] == "P003"


def test_faute_de_frappe(base, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert identifier("amoxiciline", base)[0]["id"] == "P006"


def test_inconnu(base, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert identifier("zzzqqq", base) == []


def test_candidats_tries_par_similarite_et_loins_ecartes(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    base = SimpleNamespace(
        produits={
            "moins-proche": {
                "id": "moins-proche",
                "nom": "Amoxicilina",
                "synonymes": [],
                "substances": [],
            },
            "plus-proche": {
                "id": "plus-proche",
                "nom": "Amoxicilline",
                "synonymes": [],
                "substances": [],
            },
            "inconnu": {
                "id": "inconnu",
                "nom": "Metformine",
                "synonymes": [],
                "substances": [],
            },
        }
    )

    candidats = identifier("amoxiciline", base)

    assert [produit["nom"] for produit in candidats] == [
        "Amoxicilline",
        "Amoxicilina",
    ]


def test_extrait_le_medicament_avec_groq(monkeypatch, base):
    class FauxGroq:
        def __init__(self, api_key, timeout):
            assert api_key == "cle-test"
            assert timeout == 8.0

        class chat:
            class completions:
                @staticmethod
                def create(**parametres):
                    assert parametres["model"] == "openai/gpt-oss-120b"
                    assert parametres["stream"] is False
                    return SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(content='{"medicaments":[{"nom":"Ibuprofène","principes_actifs":["ibuprofène"]}]}')
                            )
                        ]
                    )

    monkeypatch.setenv("LLM_API_KEY", "cle-test")
    monkeypatch.setenv("LLM_MODELE", "openai/gpt-oss-120b")
    monkeypatch.setattr("app.identification.Groq", FauxGroq)

    candidats = identifier("J'ai pris ce médicament pour mon mal de tête.", base)
    assert candidats[0]["id"] == "P003"


def test_extraction_groq_inconnue_renvoie_liste_vide(monkeypatch, base):
    class FauxGroq:
        def __init__(self, api_key, timeout):
            pass

        class chat:
            class completions:
                @staticmethod
                def create(**parametres):
                    return SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(content='{"medicaments":[{"nom":"Médicament imaginaire","principes_actifs":[]}]}')
                            )
                        ]
                    )

    monkeypatch.setenv("LLM_API_KEY", "cle-test")
    monkeypatch.setattr("app.identification.Groq", FauxGroq)

    assert identifier("un produit inconnu", base) == []


def test_renvoie_au_plus_trois_candidats(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    produits = {
        str(i): {
            "id": str(i),
            "nom": f"Produit {i}",
            "synonymes": ["medicament"],
            "substances": [],
        }
        for i in range(4)
    }
    base = SimpleNamespace(produits=produits)

    assert len(identifier("medicament", base)) == 3


def _faux_groq(reponse):
    def reponse_json():
        medicaments = [] if not reponse else [{"nom": reponse, "principes_actifs": []}]
        return '{"medicaments":' + json.dumps(medicaments, ensure_ascii=False) + "}"

    class FauxGroq:
        def __init__(self, api_key, timeout):
            pass

        class chat:
            class completions:
                @staticmethod
                def create(**parametres):
                    return SimpleNamespace(choices=[SimpleNamespace(
                        message=SimpleNamespace(content=reponse_json()))])
    return FauxGroq


def test_reponse_vide_du_llm_recherche_dans_le_texte(monkeypatch, base):
    """Le LLM ne renvoie rien : le bot cherche quand même dans ce qu'on a tapé."""
    monkeypatch.setenv("LLM_API_KEY", "cle-test")
    monkeypatch.setattr("app.identification.Groq", _faux_groq(""))
    assert identifier("ibuprofene", base)[0]["id"] == "P003"


def test_nom_du_llm_absent_de_la_base_recherche_dans_le_texte(monkeypatch, base):
    monkeypatch.setenv("LLM_API_KEY", "cle-test")
    monkeypatch.setattr("app.identification.Groq", _faux_groq("Advil"))
    assert identifier("ibuprofene 400", base)[0]["id"] == "P003"


def test_modele_choisi_dans_env(monkeypatch, base):
    vus = []

    class FauxGroq(_faux_groq("Ibuprofène")):
        class chat:
            class completions:
                @staticmethod
                def create(**parametres):
                    vus.append(parametres["model"])
                    return SimpleNamespace(choices=[SimpleNamespace(
                        message=SimpleNamespace(content='{"medicaments":[{"nom":"Ibuprofène","principes_actifs":[]}]}'))])

    monkeypatch.setenv("LLM_API_KEY", "cle-test")
    monkeypatch.setenv("LLM_MODELE", "autre-modele")
    monkeypatch.setattr("app.identification.Groq", FauxGroq)
    identifier("ibuprofene", base)
    assert vus == ["autre-modele"]


def test_nom_exact_avant_nom_qui_le_contient(monkeypatch):
    """Régression : « fer » doit proposer Fer avant Déférasirox, Défériprone, Déféroxamine."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    noms = ["Déférasirox", "Défériprone", "Déféroxamine", "Fer", "Ferrostrane"]
    base = SimpleNamespace(produits={
        f"P{i}": {"id": f"P{i}", "nom": n, "synonymes": [], "substances": []} for i, n in enumerate(noms)})
    assert [p["nom"] for p in identifier("fer", base)] == ["Fer", "Ferrostrane", "Déférasirox"]
