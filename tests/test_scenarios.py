"""Scénarios d'acceptation du dossier de conception (tableau 6.1), testés de bout en bout.

Chaque test enchaîne les vrais modules de plusieurs lots, sur le jeu figé
tests/donnees_test.json. Le scénario de la soutenance, joué sur la vraie base, est dans
tests/test_demo.py (docs/scenario_demonstration.md).

Ce qui n'est pas automatisable (vraie photo, Telegram sur téléphone, SC-9 réel) se vérifie
à la main avec la feuille de résultats du scénario.
"""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app import atlas, messages, moteur, photo
from app.identification import identifier
from app.profils import Profils, pseudonyme
from app.service import reponse

SANS_LLM = {"reformuler": lambda rapport: None}


def verifier(saisie, profil, base):
    """Ce que fait le bot : identifier, prendre le premier candidat, analyser, répondre."""
    candidats = identifier(saisie, base)
    assert candidats, f"« {saisie} » n'est pas reconnu"
    produit = candidats[0]
    return produit, moteur.analyser(profil, produit, base), reponse(profil, produit, base, **SANS_LLM)


def test_sc1_ibuprofene_sous_warfarine_et_metformine(base, patient):
    produit, rapport, texte = verifier("ibuprofene 400", patient, base)
    assert produit["id"] == "P003"
    assert rapport["niveau"] == "DECONSEILLEE"
    assert {a["gravite"] for a in rapport["alertes"]} == {"DECONSEILLEE", "A_PRENDRE_EN_COMPTE"}
    assert "🟠" in texte and "🔵" in texte
    assert "Sources :" in texte and "pharmacien" in texte


def test_sc2_faute_de_frappe_et_allergie(base, patient):
    produit, rapport, texte = verifier("amoxiciline", patient, base)
    assert produit["id"] == "P006"
    assert rapport["niveau"] == "CONTRE_INDICATION"
    assert rapport["alertes"][0]["type"] == "ALLERGIE"
    assert "🔴" in texte


def test_sc3_plante_contre_indiquee(base, patient):
    produit, rapport, texte = verifier("millepertuis", patient, base)
    assert produit["id"] == "P008"
    assert rapport["niveau"] == "CONTRE_INDICATION"
    assert any(a["type"] == "INTERACTION" and a["regle"] for a in rapport["alertes"])
    assert "🔴" in texte


def test_sc4_plante_non_documentee(base, patient):
    """Substance non documentée : refus motivé (gris), jamais « aucune interaction »."""
    produit, rapport, texte = verifier("moringa", patient, base)
    assert produit["id"] == "P011"
    assert rapport["niveau"] == "INFORMATION_INSUFFISANTE"
    assert "⚪" in texte and "pharmacien" in texte


def test_sc5_question_si_grossesse_inconnue(base, patient):
    profil = dict(patient, conditions={})
    _, rapport, texte = verifier("ibuprofene", profil, base)
    assert rapport["questions"]
    assert "❓" in texte


def vision_simulee(monkeypatch, contenu):
    """Modèle de vision simulé : aucune photo ne sort de la machine."""
    class Rep:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": contenu}}]}
    monkeypatch.setenv("VISION_MODELE", "modele-test")
    monkeypatch.setenv("VISION_BASE_URL", "https://exemple.invalid/v1")
    monkeypatch.setenv("VISION_API_KEY", "cle-test")
    monkeypatch.setenv("LLM_API_KEY", "")               # identification sans LLM
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Rep())


def lecture(*medicaments):
    """Réponse JSON du modèle de vision (format de photo.CONSIGNE)."""
    return json.dumps({"medicaments": [
        {"nom": nom, "principes_actifs": principes, "origine": "emballage" if principes else ""}
        for nom, principes in medicaments]}, ensure_ascii=False)


def test_scp_photo_lue_puis_proposee(monkeypatch, base):
    vision_simulee(monkeypatch, lecture(("Doliprane 1000 mg", ["paracétamol"])))
    nom = photo.lire_nom(b"\xff\xd8...")
    assert nom and identifier(nom, base)[0]["id"] == "P005"


def test_scp_photo_nom_seul_lisible(monkeypatch, base):
    """Régression : une boîte dont seul le nom est lisible n'est pas jetée."""
    vision_simulee(monkeypatch, lecture(("Doliprane 1000 mg", [])))
    nom = photo.lire_nom(b"\xff\xd8...")
    assert nom == "Doliprane 1000 mg"
    assert identifier(nom, base)[0]["id"] == "P005"


def test_scp_photo_floue(monkeypatch):
    vision_simulee(monkeypatch, "UNREADABLE")
    assert photo.lire_nom(b"\xff\xd8...") is None
    assert "tapez" in messages.REFUS_PHOTO.lower()


# ---- Scénarios joués à travers le bot, avec un faux Telegram ------------------------------
@pytest.fixture
def telegram(monkeypatch, tmp_path, base):
    """Envoie un message ou une commande au bot et renvoie ses réponses (sans Atlas)."""
    monkeypatch.setattr(atlas, "adresse", lambda: None)
    from app import bot
    profils = Profils(tmp_path / "profils.json")
    monkeypatch.setattr(bot, "base", base)
    monkeypatch.setattr(bot, "profils", profils)

    def envoyer(gestionnaire, texte="", args=()):
        reponses = []

        async def reply_text(t, **options):
            reponses.append(t)
        message = SimpleNamespace(text=texte, reply_text=reply_text)
        update = SimpleNamespace(message=message, effective_message=message,
                                 effective_user=SimpleNamespace(id=42))
        ctx = SimpleNamespace(args=list(args), user_data={})
        asyncio.run(getattr(bot, gestionnaire)(update, ctx))
        return reponses

    return SimpleNamespace(envoyer=envoyer, profils=profils, pid=pseudonyme(42))


def test_sc6_demande_de_prescription_refusee(telegram):
    telegram.profils.creer(telegram.pid)
    reponses = telegram.envoyer("texte", "Que dois-je prendre contre la fièvre ?")
    assert reponses == [messages.REFUS_PRESCRIPTION]


def test_sc7_sans_llm_memes_alertes(monkeypatch, base, patient):
    from app import llm
    for variable in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODELE"):
        monkeypatch.setenv(variable, "")       # vide : le .env ne peut pas la remplacer
    produit = base.produits["P003"]
    rapport = moteur.analyser(patient, produit, base)
    assert llm.reformuler(rapport) is None                      # LLM coupé
    texte = reponse(patient, produit, base)                     # réglage réel, sans LLM
    assert rapport["niveau"] == "DECONSEILLEE"
    assert all(a["titre"] in texte for a in rapport["alertes"])  # mêmes alertes, message préétabli


def test_sc8_suppression_du_profil(telegram):
    telegram.profils.creer(telegram.pid)
    telegram.profils.modifier(telegram.pid, "traitements", ["P001"])
    telegram.envoyer("supprimer")
    assert telegram.profils.lire(telegram.pid) is None
    assert Profils(telegram.profils.fichier).lire(telegram.pid) is None    # effacé du fichier
    assert "/start" in " ".join(telegram.envoyer("profil"))
