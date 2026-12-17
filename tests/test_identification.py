import pytest

from app.identification import identifier

# Retirer @a_faire des tests une fois la fonction développée.
a_faire = pytest.mark.xfail(reason="lot B : à développer")


def test_nom_exact(base):
    assert identifier("Ibuprofène 400", base)[0]["id"] == "P003"


@a_faire
def test_faute_de_frappe(base):
    assert identifier("amoxiciline", base)[0]["id"] == "P006"


def test_inconnu(base):
    assert identifier("zzzqqq", base) == []
