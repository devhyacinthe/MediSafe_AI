"""Données communes aux tests. Les tests utilisent un jeu FIGÉ (tests/donnees_test.json),
indépendant de app/donnees/base.json : le lot A peut enrichir la vraie base sans casser
les tests des autres lots."""
import os
from pathlib import Path

import pytest

# Les tests n'appellent jamais le réseau (Groq, vision, Atlas). Une variable VIDE n'est pas
# remplacée par load_dotenv : le .env du développeur ne peut donc pas s'y glisser, même
# quand un module le charge à l'import. Un test qui a besoin d'une clé la pose lui-même
# avec monkeypatch.setenv.
for _variable in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODELE", "VISION_MODELE",
                  "VISION_BASE_URL", "VISION_API_KEY", "MONGODB_URI", "MONGODB_PROFILS_URI"):
    os.environ[_variable] = ""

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
