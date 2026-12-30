from app.profils import Profils, pseudonyme


def test_cycle_de_vie(tmp_path):
    pr = Profils(tmp_path / "p.json")
    pid = pseudonyme(12345)
    assert pr.lire(pid) is None                       # rien sans consentement
    pr.creer(pid)
    pr.modifier(pid, "traitements", ["P001"])
    assert Profils(tmp_path / "p.json").lire(pid)["traitements"] == ["P001"]
    pr.supprimer(pid)
    assert Profils(tmp_path / "p.json").lire(pid) is None
    assert "12345" not in (tmp_path / "p.json").read_text()


# ---- Profils sur Atlas (option MONGODB_PROFILS_URI), sans réseau -------------------------
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app import profils as module_profils


class FausseCollection:
    """Imite les quelques appels pymongo utilisés ; « panne » simule Atlas injoignable."""
    def __init__(self):
        self.docs, self.panne = {}, False

    def _verifier(self):
        if self.panne:
            raise ServerSelectionTimeoutError("Atlas injoignable")

    def update_one(self, filtre, maj, upsert=False):
        self._verifier()
        pid = filtre["_id"]
        if pid not in self.docs and upsert:
            self.docs[pid] = dict(maj.get("$setOnInsert", {}))
        if pid in self.docs:
            self.docs[pid].update(maj.get("$set", {}))
        return type("R", (), {"matched_count": int(pid in self.docs)})()

    def find_one(self, filtre, projection=None):
        self._verifier()
        return self.docs.get(filtre["_id"])

    def delete_one(self, filtre):
        self._verifier()
        return type("R", (), {"deleted_count": int(self.docs.pop(filtre["_id"], None) is not None)})()


@pytest.fixture
def sur_atlas(tmp_path, monkeypatch):
    monkeypatch.setattr(module_profils, "FICHIER", tmp_path / "profils.json")
    monkeypatch.setenv("MONGODB_PROFILS_URI", "mongodb+srv://exemple.invalid")
    pr = Profils()
    pr._collection = FausseCollection()
    return pr


def test_atlas_cycle_de_vie_sans_fichier(sur_atlas, tmp_path):
    pid = pseudonyme(1)
    sur_atlas.creer(pid)
    sur_atlas.modifier(pid, "allergies", ["penicillines"])
    assert sur_atlas.lire(pid)["allergies"] == ["penicillines"]
    assert not (tmp_path / "profils.json").exists()      # rien d'écrit ailleurs
    assert sur_atlas.supprimer(pid) is True
    assert sur_atlas.lire(pid) is None


def test_atlas_en_panne_pas_de_repli_silencieux(sur_atlas, tmp_path):
    """Atlas tombe : on n'écrit pas dans le fichier et on n'annonce pas une fausse suppression."""
    pid = pseudonyme(2)
    sur_atlas.creer(pid)
    sur_atlas._collection.panne = True
    with pytest.raises(ServerSelectionTimeoutError):
        sur_atlas.supprimer(pid)                          # le bot affichera « Une erreur… »
    with pytest.raises(ServerSelectionTimeoutError):
        sur_atlas.modifier(pid, "traitements", ["P001"])
    assert not (tmp_path / "profils.json").exists()
    sur_atlas._collection.panne = False
    assert sur_atlas.lire(pid) is not None               # le profil n'a pas été perdu de vue
    assert sur_atlas.supprimer(pid) is True


def test_supprimer_efface_aussi_un_ancien_fichier(sur_atlas, tmp_path):
    """Une ancienne version a pu écrire dans le fichier : /supprimer l'efface aussi."""
    pid = pseudonyme(3)
    (tmp_path / "profils.json").write_text('{"%s": {"traitements": []}}' % pid, encoding="utf-8")
    assert sur_atlas.supprimer(pid) is True
    assert pid not in (tmp_path / "profils.json").read_text(encoding="utf-8")
