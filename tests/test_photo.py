import base64
import json

import httpx

from app import photo


class Reponse:
    def __init__(self, contenu):
        self.contenu = contenu

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self.contenu}}]}


def configurer_fallback(monkeypatch):
    monkeypatch.setenv("VISION_MODELE", "modele-test")
    monkeypatch.setenv("VISION_BASE_URL", "")
    monkeypatch.setenv("LLM_BASE_URL", "https://exemple.invalid/v1")
    monkeypatch.setenv("VISION_API_KEY", "")
    monkeypatch.setenv("LLM_API_KEY", "cle-test")


def test_sans_modele_configure(monkeypatch):
    for variable in (
        "VISION_MODELE",
        "VISION_BASE_URL",
        "VISION_API_KEY",
        "LLM_BASE_URL",
        "LLM_API_KEY",
    ):
        monkeypatch.setenv(variable, "")
    assert photo.lire_nom(b"\xff\xd8...") is None


def test_lecture_nom_et_principe_actif(monkeypatch, base):
    from app.identification import identifier

    configurer_fallback(monkeypatch)
    image = b"\xff\xd8image-test"
    contenu = json.dumps({"medicaments": [{"nom": "Doliprane 1000 mg", "principes_actifs": ["paracétamol"], "origine": "emballage"}]})

    def faux_post(url, *, headers, json, timeout):
        assert url == "https://exemple.invalid/v1/chat/completions"
        assert headers == {"Authorization": "Bearer cle-test"}
        assert headers["Authorization"].startswith("Bearer ")
        assert headers["Authorization"].endswith("cle-test")
        assert json["model"] == "modele-test"
        assert json["messages"][1]["content"][1]["image_url"]["url"] == (
            "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")
        )
        assert timeout == 8.0
        return Reponse(contenu)

    monkeypatch.setattr(httpx, "post", faux_post)
    nom = photo.lire_nom(image)

    assert nom == "Doliprane 1000 mg (principe actif : paracétamol)"
    monkeypatch.setenv("LLM_API_KEY", "")
    assert identifier(nom, base)[0]["id"] == "P005"


def test_photo_illisible(monkeypatch):
    configurer_fallback(monkeypatch)
    for resultat in ("ILLISIBLE", "UNREADABLE"):
        monkeypatch.setattr(httpx, "post", lambda *a, r=resultat, **k: Reponse(r))
        assert photo.lire_nom(b"\xff\xd8...") is None


def test_cle_vision_prioritaire(monkeypatch):
    configurer_fallback(monkeypatch)
    monkeypatch.setenv("VISION_API_KEY", "cle-vision")

    def faux_post(url, *, headers, json, timeout):
        assert headers["Authorization"].startswith("Bearer ")
        assert headers["Authorization"].endswith("cle-vision")
        return Reponse(__import__("json").dumps({"medicaments": [{"nom": "Doliprane", "principes_actifs": ["paracetamol"], "origine": "emballage"}]}))

    monkeypatch.setattr(httpx, "post", faux_post)
    assert photo.lire_nom(b"image-test") == (
        "Doliprane (principe actif : paracetamol)"
    )


def test_reponse_sans_principe_actif_refusee(monkeypatch):
    configurer_fallback(monkeypatch)
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **k: Reponse("Nom : Doliprane 1000 mg"),
    )
    assert photo.lire_nom(b"\xff\xd8...") is None


def test_panne_api_retourne_none(monkeypatch):
    configurer_fallback(monkeypatch)

    def panne(*args, **kwargs):
        raise httpx.TimeoutException("délai dépassé")

    monkeypatch.setattr(httpx, "post", panne)
    assert photo.lire_nom(b"\xff\xd8...") is None
