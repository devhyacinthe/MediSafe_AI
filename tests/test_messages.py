"""Présentation des réponses dans Telegram : couleurs, bandeau, légende, questions."""
import asyncio
from types import SimpleNamespace

import pytest

from app import atlas, messages, moteur
from app.profils import Profils, pseudonyme
from app.service import reponse

SANS_LLM = {"reformuler": lambda rapport: None}
LLM_OK = "Ce mélange augmente le risque de saignement. Demandez l'avis d'un pharmacien."


def test_chaque_niveau_a_sa_couleur_et_son_sens():
    assert set(messages.COULEUR) == set(messages.LIBELLE) == set(messages.SENS) \
        == set(messages.ORIENTATION)
    assert len(set(messages.COULEUR.values())) == len(messages.COULEUR)   # couleurs distinctes
    for g, couleur in messages.COULEUR.items():
        assert f"{couleur} {messages.LIBELLE[g]}" in messages.LEGENDE


def test_bandeau_couleur_du_niveau(base, patient):
    texte = reponse(patient, base.produits["P003"], base, **SANS_LLM)
    premiere = texte.splitlines()[0]
    assert premiere.startswith("🟠🟠🟠") and "ASSOCIATION DÉCONSEILLÉE" in premiere
    assert "💊 Ibuprofène 400 mg" in texte


@pytest.mark.parametrize("reformuler", [lambda r: None, lambda r: LLM_OK],
                         ids=["sans LLM", "avec LLM"])
def test_chaque_alerte_garde_sa_couleur(base, patient, reformuler):
    """Avec ou sans LLM, chaque alerte du moteur s'affiche avec sa couleur et son titre."""
    rapport = moteur.analyser(patient, base.produits["P003"], base)
    texte = reponse(patient, base.produits["P003"], base, reformuler=reformuler)
    for a in rapport["alertes"]:
        assert f"{messages.COULEUR[a['gravite']]} {messages.LIBELLE[a['gravite']]}" in texte
        assert a["titre"] in texte
    assert "2 alertes :" in texte


def test_detail_sans_llm(base, patient):
    texte = reponse(patient, base.produits["P003"], base, **SANS_LLM)
    assert "• Pourquoi :" in texte and "• Que faire :" in texte


def test_sans_alerte_bandeau_vert_et_prudence(base):
    p = {"traitements": [], "allergies": [], "conditions": {"GROSSESSE": False}}
    texte = reponse(p, base.produits["P005"], base, **SANS_LLM)
    assert texte.startswith("🟢🟢🟢")
    assert "ne garantit pas l'absence de risque" in texte


def test_pied_complet(base, patient):
    texte = reponse(patient, base.produits["P003"], base, **SANS_LLM)
    assert "👉 " + messages.ORIENTATION["DECONSEILLEE"] in texte
    assert "📚 Sources :" in texte and "🗂 Base : version" in texte
    assert texte.endswith(messages.AVERTISSEMENT)


# ---- Questions du rapport : boutons Oui / Non dans le bot ----------------------------------

@pytest.fixture
def bot(monkeypatch, tmp_path, base):
    monkeypatch.setattr(atlas, "adresse", lambda: None)
    from app import bot
    profils = Profils(tmp_path / "profils.json")
    profils.creer(pseudonyme(7))
    monkeypatch.setattr(bot, "base", base)
    monkeypatch.setattr(bot, "profils", profils)
    monkeypatch.setattr(bot, "reponse", lambda p, produit, b: reponse(p, produit, b, **SANS_LLM))
    return SimpleNamespace(module=bot, profils=profils, pid=pseudonyme(7))


def cliquer(bot, donnee):
    envois = []

    async def reply_text(texte, reply_markup=None):
        envois.append((texte, reply_markup))

    async def rien(*args, **kwargs):
        pass
    message = SimpleNamespace(reply_text=reply_text)
    requete = SimpleNamespace(data=donnee, answer=rien, edit_message_reply_markup=rien)
    update = SimpleNamespace(callback_query=requete, effective_message=message,
                             effective_user=SimpleNamespace(id=7))
    asyncio.run(bot.module.bouton(update, SimpleNamespace(user_data={})))
    return envois


def donnees(clavier):
    return [b.callback_data for ligne in clavier.inline_keyboard for b in ligne]


def test_question_proposee_en_boutons(bot):
    texte, clavier = cliquer(bot, "verif:P003")[-1]
    assert "Êtes-vous enceinte ?" in texte
    assert donnees(clavier) == ["sitverif:GROSSESSE:oui:P003", "sitverif:GROSSESSE:non:P003"]


def test_reponse_a_la_question_relance_la_verification(bot):
    envois = cliquer(bot, "sitverif:GROSSESSE:oui:P003")
    assert bot.profils.lire(bot.pid)["conditions"]["GROSSESSE"] is True
    texte, clavier = envois[-1]
    assert texte.startswith("🔴🔴🔴") and clavier is None      # plus de question


def test_pas_de_bouton_sans_question(bot):
    bot.profils.modifier(bot.pid, "conditions", {"GROSSESSE": False})
    assert cliquer(bot, "verif:P003")[-1][1] is None


# ---- Indicateur « MediSafe écrit… » -----------------------------------------------------

def update_avec_chat(actions):
    async def send_action(action):
        actions.append(action)
    return SimpleNamespace(effective_chat=SimpleNamespace(send_action=send_action))


def test_indicateur_pendant_un_traitement_rapide():
    from app import bot
    actions = []
    resultat = asyncio.run(bot.en_ecrivant(update_avec_chat(actions), lambda x: x * 2, 21))
    assert resultat == 42 and actions == ["typing"]


def test_indicateur_renvoye_tant_que_ca_dure(monkeypatch):
    import time

    from app import bot
    monkeypatch.setattr(bot, "RAPPEL_ECRITURE", 0.02)
    actions = []
    asyncio.run(bot.en_ecrivant(update_avec_chat(actions), time.sleep, 0.15))
    assert len(actions) >= 3 and set(actions) == {"typing"}


def test_indicateur_en_panne_sans_effet():
    """Une erreur d'envoi de l'indicateur ne doit pas empêcher la réponse."""
    from app import bot

    async def panne(action):
        raise RuntimeError("réseau")
    update = SimpleNamespace(effective_chat=SimpleNamespace(send_action=panne))
    assert asyncio.run(bot.en_ecrivant(update, lambda: "ok")) == "ok"


def test_verification_affiche_l_indicateur(bot):
    actions = []
    envois = []

    async def reply_text(texte, reply_markup=None):
        envois.append(texte)

    async def rien(*args, **kwargs):
        pass
    update = update_avec_chat(actions)
    update.callback_query = SimpleNamespace(data="verif:P003", answer=rien,
                                            edit_message_reply_markup=rien)
    update.effective_message = SimpleNamespace(reply_text=reply_text)
    update.effective_user = SimpleNamespace(id=7)
    asyncio.run(bot.module.bouton(update, SimpleNamespace(user_data={})))
    assert "typing" in actions and envois
