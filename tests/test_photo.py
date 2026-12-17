import httpx
import pytest

from app import photo

# Retirer @a_faire des tests une fois la fonction développée.
a_faire = pytest.mark.xfail(reason="lot B : à développer")


def test_sans_modele_configure(monkeypatch):
    monkeypatch.delenv("VISION_MODELE", raising=False)
    assert photo.lire_nom(b"\xff\xd8...") is None


@a_faire
def test_lecture_puis_identification(monkeypatch, base):
    from app.identification import identifier

    class Rep:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": "Doliprane 1000 mg"}}]}
    monkeypatch.setenv("VISION_MODELE", "modele-test")
    monkeypatch.setenv("LLM_BASE_URL", "https://exemple.invalid/v1")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Rep())
    nom = photo.lire_nom(b"\xff\xd8...")
    assert identifier(nom, base)[0]["id"] == "P005"


def test_photo_illisible(monkeypatch):
    class Rep:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": "ILLISIBLE"}}]}
    monkeypatch.setenv("VISION_MODELE", "modele-test")
    monkeypatch.setenv("LLM_BASE_URL", "https://exemple.invalid/v1")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Rep())
    assert photo.lire_nom(b"\xff\xd8...") is None
