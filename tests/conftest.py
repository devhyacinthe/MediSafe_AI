"""Données communes aux tests. Les tests utilisent un jeu FIGÉ (tests/donnees_test.json),
indépendant de app/donnees/base.json : le lot A peut enrichir la vraie base sans casser
les tests des autres lots."""
from pathlib import Path

import pytest

from app.base import Base

JEU_TEST = Path(__file__).parent / "donnees_test.json"


@pytest.fixture
def base():
    return Base(JEU_TEST)


@pytest.fixture
def patient():
    """Profil fictif : warfarine + metformine, allergie aux pénicillines, pas enceinte."""
    return {"traitements": ["P001", "P002"], "allergies": ["penicillines"],
            "conditions": {"GROSSESSE": False}}
