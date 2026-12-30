"""Vérifier plusieurs produits ensemble : avec le profil ET entre eux (moteur, identification, bot)."""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app import atlas, moteur, photo
from app.identification import extraire_medicaments, identifier_saisie, trouver_produits
from app.profils import Profils, pseudonyme
from app.service import reponse

VIDE = {"traitements": [], "allergies": [], "conditions": {}}
SANS_LLM = {"reformuler": lambda rapport: None}


def regles(rapport):
    return [a["regle"] for a in rapport["alertes"]]


# ---- Moteur -----------------------------------------------------------------------------
def test_interaction_entre_deux_produits_verifies(base):
    """Sans aucun traitement : Ibuprofène + Coumadine demandés ensemble -> R001."""
    r = moteur.analyser_plusieurs(VIDE, [base.produits["P003"], base.produits["P001"]], base)
    assert regles(r) == ["R001"]
    assert r["niveau"] == "DECONSEILLEE"
    assert r["alertes"][0]["titre"] == "Ibuprofène 400 mg + Coumadine 5 mg"
    assert r["produits"] == [{"id": "P003", "nom": "Ibuprofène 400 mg"},
                             {"id": "P001", "nom": "Coumadine 5 mg"}]
    assert r["produit"] == {"id": "P003+P001", "nom": "Ibuprofène 400 mg + Coumadine 5 mg"}


def test_chaque_paire_comparee_une_seule_fois(base):
    produits = [base.produits[i] for i in ("P001", "P003", "P004")]
    r = moteur.analyser_plusieurs(VIDE, produits, base)
    assert sorted(regles(r)) == ["R001", "R002", "R007"]      # 3 paires, 3 alertes
    assert r["niveau"] == "CONTRE_INDICATION"


def test_ordre_des_produits_sans_effet_sur_les_alertes(base):
    a = moteur.analyser_plusieurs(VIDE, [base.produits["P001"], base.produits["P004"]], base)
    b = moteur.analyser_plusieurs(VIDE, [base.produits["P004"], base.produits["P001"]], base)
    assert regles(a) == regles(b) and a["niveau"] == b["niveau"]


def test_avec_le_profil_et_entre_eux(base, patient):
    """Patient sous Coumadine + Glucophage : Ibuprofène et Aspirine vérifiés ensemble."""
    r = moteur.analyser_plusieurs(patient, [base.produits["P003"], base.produits["P004"]], base)
    assert sorted(regles(r)) == ["R001", "R002", "R006", "R007"]


def test_produit_deja_suivi_compte_une_fois(base):
    profil = {**VIDE, "traitements": ["P001"]}
    r = moteur.analyser_plusieurs(profil, [base.produits["P001"], base.produits["P003"]], base)
    assert regles(r) == ["R001"]
    assert all(a["type"] != "DUPLICATION" for a in r["alertes"])


def test_un_seul_produit_meme_rapport_qu_avant(base, patient):
    p = base.produits["P003"]
    assert moteur.analyser_plusieurs(patient, [p, p], base) == moteur.analyser(patient, p, base)


def test_situation_et_question_pour_chaque_produit(base):
    produits = [base.produits["P003"], base.produits["P004"]]
    r = moteur.analyser_plusieurs(VIDE, produits, base)
    assert r["questions"].count("Êtes-vous enceinte ?") == 1      # posée une seule fois
    assert len(r["questions"]) == 2                               # + moins de 15 ans (R011)
    enceinte = {**VIDE, "conditions": {"GROSSESSE": True}}
    r = moteur.analyser_plusieurs(enceinte, produits, base)
    assert {"R008", "R009"} <= set(regles(r))


def test_reponse_affiche_tous_les_produits(base):
    texte = reponse(VIDE, [base.produits["P003"], base.produits["P001"]], base, **SANS_LLM)
    assert "💊 Ibuprofène 400 mg + Coumadine 5 mg" in texte
    assert "🟠🟠🟠" in texte


# ---- Identification ---------------------------------------------------------------------
@pytest.fixture
def sans_llm(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")


@pytest.mark.parametrize("saisie", ["advil et coumadine", "advil, coumadine", "Advil + Coumadine"])
def test_plusieurs_noms_sans_llm(sans_llm, base, saisie):
    trouves, inconnus = identifier_saisie(saisie, base)
    assert [t["candidats"][0]["id"] for t in trouves] == ["P003", "P001"]
    assert inconnus == []


def test_nom_inconnu_signale(sans_llm, base):
    trouves, inconnus = identifier_saisie("advil, produitimaginaire", base)
    assert [t["candidats"][0]["id"] for t in trouves] == ["P003"]
    assert inconnus == ["produitimaginaire"]


def test_un_seul_nom_inchange(sans_llm, base):
    assert extraire_medicaments("doliprane") == [{"nom": "doliprane", "principes_actifs": []}]
    trouves, _ = identifier_saisie("doliprane", base)
    assert len(trouves) == 1 and trouves[0]["candidats"][0]["id"] == "P005"


def test_principe_actif_lu_si_nom_inconnu(base):
    """Boîte au nom absent de la base : on cherche le principe actif lu (confirmé par l'utilisateur)."""
    trouves, inconnus = trouver_produits(
        [{"nom": "Nurofen", "principes_actifs": ["ibuprofène"]}], base)
    assert trouves[0]["candidats"][0]["id"] == "P003" and inconnus == []


# ---- Bot --------------------------------------------------------------------------------
@pytest.fixture
def bot(monkeypatch, tmp_path, base, sans_llm):
    monkeypatch.setattr(atlas, "adresse", lambda: None)
    from app import bot
    profils = Profils(tmp_path / "profils.json")
    profils.creer(pseudonyme(7))
    monkeypatch.setattr(bot, "base", base)
    monkeypatch.setattr(bot, "profils", profils)
    monkeypatch.setattr(bot, "reponse", lambda p, produit, b: reponse(p, produit, b, **SANS_LLM))
    ctx = SimpleNamespace(args=[], user_data={}, chat_data={})

    def appeler(gestionnaire, update):
        envois = []

        async def reply_text(texte, reply_markup=None):
            envois.append((texte, reply_markup))
        update.effective_message = SimpleNamespace(reply_text=reply_text)
        update.message = getattr(update, "message", None) or update.effective_message
        update.effective_user = SimpleNamespace(id=7)
        asyncio.run(getattr(bot, gestionnaire)(update, ctx))
        return envois

    def ecrire(texte):
        envois = []

        async def reply_text(t, reply_markup=None):
            envois.append((t, reply_markup))
        message = SimpleNamespace(text=texte, reply_text=reply_text)
        update = SimpleNamespace(message=message, effective_message=message,
                                 effective_user=SimpleNamespace(id=7))
        asyncio.run(bot.texte(update, ctx))
        return envois

    def cliquer(donnee):
        async def rien(*args, **kwargs):
            pass
        requete = SimpleNamespace(data=donnee, answer=rien, edit_message_reply_markup=rien)
        return appeler("bouton", SimpleNamespace(callback_query=requete))

    return SimpleNamespace(module=bot, ecrire=ecrire, cliquer=cliquer, ctx=ctx, appeler=appeler)


def donnees(clavier):
    return [b.callback_data for ligne in clavier.inline_keyboard for b in ligne]


def test_bot_deux_produits_choisis_puis_verifies_ensemble(bot):
    envois = bot.ecrire("advil et coumadine")
    assert "2 produits" in envois[0][0]
    texte, clavier = envois[-1]
    assert "(1/2)" in texte and "choix:P003" in donnees(clavier) and "choix:-" in donnees(clavier)
    texte, clavier = bot.cliquer("choix:P003")[-1]
    assert "(2/2)" in texte and "choix:P001" in donnees(clavier)
    texte, _ = bot.cliquer("choix:P001")[-1]
    assert "💊 Ibuprofène 400 mg + Coumadine 5 mg" in texte
    assert "🟠" in texte                                       # R001 : déconseillée
    assert "selection" not in bot.ctx.user_data


def test_bot_question_relance_tous_les_produits(bot):
    bot.ecrire("advil, aspirine")
    bot.cliquer("choix:P003")
    texte, clavier = bot.cliquer("choix:P004")[-1]
    assert "Êtes-vous enceinte ?" in texte
    assert "sitverif:GROSSESSE:oui:P003,P004" in donnees(clavier)
    assert all(len(d.encode()) <= 64 for d in donnees(clavier))     # limite Telegram
    texte, _ = bot.cliquer("sitverif:GROSSESSE:oui:P003,P004")[-1]
    assert "🔴🔴🔴" in texte and "Ibuprofène 400 mg + Aspirine 500 mg" in texte


def test_bot_passer_un_produit(bot):
    bot.ecrire("advil, coumadine")
    bot.cliquer("choix:-")
    texte, _ = bot.cliquer("choix:P001")[-1]
    assert "💊 Coumadine 5 mg" in texte and "+" not in texte.split("\n")[1]


def test_bot_ancien_bouton_ignore(bot):
    assert "plus active" in bot.cliquer("choix:P003")[-1][0]


def test_bot_un_seul_produit_comme_avant(bot):
    texte, clavier = bot.ecrire("doliprane")[-1]
    assert "Est-ce bien ce produit ?" in texte and donnees(clavier)[0] == "verif:P005"


def test_bot_album_lu_en_une_fois(bot, monkeypatch):
    """Deux photos d'un même album : une seule lecture, puis la sélection des 2 produits."""
    lus = []

    def lire(images):
        lus.append(len(images))
        return {"medicaments": [{"nom": "Advil", "principes_actifs": [], "origine": ""},
                                {"nom": "Coumadine", "principes_actifs": [], "origine": ""}],
                "photos_non_lues": []}
    monkeypatch.setattr(bot.module, "lire_medicaments", lire)
    monkeypatch.setattr(bot.module, "ATTENTE_ALBUM", 0)
    taches = []

    async def scenario():
        envois = []

        async def reply_text(t, reply_markup=None):
            envois.append((t, reply_markup))

        async def fichier():
            return SimpleNamespace(download_as_bytearray=_octets)
        for _ in range(2):
            message = SimpleNamespace(photo=[SimpleNamespace(get_file=fichier)],
                                      media_group_id="album1", reply_text=reply_text)
            update = SimpleNamespace(message=message, effective_message=message,
                                     effective_user=SimpleNamespace(id=7))
            await bot.module.photo(update, bot.ctx)
        await asyncio.gather(*taches)
        return envois

    async def _octets():
        return bytearray(b"\xff\xd8photo")
    bot.ctx.application = SimpleNamespace(
        create_task=lambda coro, update=None: taches.append(asyncio.ensure_future(coro)))
    envois = asyncio.run(scenario())
    assert lus == [2]                                          # les 2 photos, lues ensemble
    assert "Advil, Coumadine" in envois[0][0] and "(1/2)" in envois[-1][0]


def test_photo_plusieurs_boites(monkeypatch):
    contenu = json.dumps({"medicaments": [
        {"nom": "Advil 400 mg", "principes_actifs": ["ibuprofène"], "origine": "emballage"},
        {"nom": "Coumadine", "principes_actifs": [], "origine": ""}]})

    class Rep:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": contenu}}]}
    for v, valeur in (("VISION_MODELE", "m"), ("VISION_BASE_URL", "https://exemple.invalid/v1"),
                      ("VISION_API_KEY", "cle-test")):
        monkeypatch.setenv(v, valeur)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Rep())
    lu = photo.lire_medicaments([b"\xff\xd8..."])
    assert [m["nom"] for m in lu["medicaments"]] == ["Advil 400 mg", "Coumadine"]
    assert lu["photos_non_lues"] == []


def test_bot_ajouter_plusieurs_traitements(bot):
    update = SimpleNamespace()
    bot.ctx.args = ["coumadine", "et", "glucophage"]
    envois = bot.appeler("ajouter", update)
    bot.ctx.args = []
    assert len(envois) == 2
    assert "« coumadine »" in envois[0][0] and "ajout:P001" in donnees(envois[0][1])
    assert "« glucophage »" in envois[1][0] and "ajout:P002" in donnees(envois[1][1])
    bot.cliquer("ajout:P001")
    bot.cliquer("ajout:P002")
    assert bot.module.profils.lire(pseudonyme(7))["traitements"] == ["P001", "P002"]
