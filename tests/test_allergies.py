"""Une allergie déclarée doit déclencher l'alerte, quelle que soit la façon de l'écrire."""
import asyncio
from types import SimpleNamespace

import pytest

from app import atlas
from app.profils import Profils, pseudonyme, reconnaitre_allergie


@pytest.mark.parametrize("saisie", ["penicillines", "pénicillines", "Pénicilline",
                                    "PÉNICILLINES", "Amoxicilline", "amoxicillines"])
def test_allergie_reconnue(base, saisie):
    """Le moteur compare des clés exactes : dci « amoxicilline » ou classe « penicillines »."""
    assert set(reconnaitre_allergie(saisie, base)) & {"amoxicilline", "penicillines"}


def test_nom_de_produit(base):
    assert reconnaitre_allergie(base.produits["P003"]["nom"], base) == ["ibuprofene"]


@pytest.mark.parametrize("saisie", ["", "arachides"])
def test_allergie_inconnue(base, saisie):
    assert reconnaitre_allergie(saisie, base) == []


@pytest.fixture
def declarer(monkeypatch, tmp_path, base):
    """Exécute la vraie commande /allergie du bot, sans Telegram ni Atlas."""
    monkeypatch.setattr(atlas, "adresse", lambda: None)
    from app import bot
    profils = Profils(tmp_path / "p.json")
    profils.creer(pseudonyme(1))
    monkeypatch.setattr(bot, "base", base)
    monkeypatch.setattr(bot, "profils", profils)

    def _declarer(*mots):
        reponses = []

        async def reply_text(texte):
            reponses.append(texte)
        message = SimpleNamespace(reply_text=reply_text)
        update = SimpleNamespace(message=message, effective_message=message,
                                 effective_user=SimpleNamespace(id=1))
        asyncio.run(bot.allergie(update, SimpleNamespace(args=list(mots))))
        return profils.lire(pseudonyme(1))["allergies"], reponses[0]
    return _declarer


def test_commande_avec_accent(declarer):
    assert declarer("Pénicillines")[0] == ["penicillines"]


def test_commande_allergie_inconnue(declarer):
    allergies, reponse = declarer("arachides")
    assert allergies == [] and "non enregistrée" in reponse.lower()


def test_famille_secondaire_format_v2():
    """Format v2 : une famille présente seulement dans « classes » est reconnue."""
    base = SimpleNamespace(produits={}, substances={"carbamazepine": {
        "dci": "carbamazepine", "classe": "antiepileptiques",
        "classes": ["antiepileptiques", "anticonvulsivants metabolises"]}})
    assert reconnaitre_allergie("Anticonvulsivants métabolisés", base) == \
        ["anticonvulsivants metabolises"]
