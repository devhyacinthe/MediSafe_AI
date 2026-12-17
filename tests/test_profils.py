import pytest

from app.profils import Profils, pseudonyme

# Retirer @a_faire des tests une fois la fonction développée.
a_faire = pytest.mark.xfail(reason="lot E : à développer")


@a_faire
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
