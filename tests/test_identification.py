from app.identification import identifier


def test_nom_exact(base):
    assert identifier("Ibuprofène 400", base)[0]["id"] == "P003"


def test_faute_de_frappe(base):
    assert identifier("amoxiciline", base)[0]["id"] == "P006"


def test_inconnu(base):
    assert identifier("zzzqqq", base) == []
