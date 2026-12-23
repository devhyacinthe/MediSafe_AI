"""Le back-office (outils/back_office.html) applique les mêmes contrôles que app/validation.py.

Les constantes sont comparées à app/contrats.py ; la fonction JavaScript valider() est
exécutée avec Node.js sur des bases correctes et cassées, et doit donner exactement les
mêmes erreurs que la version Python. Sans Node.js, ces derniers tests sont ignorés.
"""
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app import contrats
from app.validation import valider

RACINE = Path(__file__).parent.parent
PAGE = (RACINE / "outils" / "back_office.html").read_text(encoding="utf-8")
JEU_TEST = json.loads((Path(__file__).parent / "donnees_test.json").read_text(encoding="utf-8"))
BASE = json.loads((RACINE / "app" / "donnees" / "base.json").read_text(encoding="utf-8"))


def constante(nom):
    return json.loads(re.search(rf"const {nom} = (\[.*?\]);", PAGE).group(1))


def test_constantes_identiques_aux_contrats():
    assert constante("GRAVITES") == contrats.GRAVITES_REGLE
    assert constante("CONDITIONS") == contrats.CONDITIONS
    assert constante("TYPES_SUBSTANCE") == contrats.TYPES_SUBSTANCE
    assert constante("STATUTS") == contrats.STATUTS
    assert f'const PREFIXE_CLASSE = "{contrats.PREFIXE_CLASSE}";' in PAGE


def test_aucune_ressource_externe():
    """Page autonome : ni script, ni police, ni appel réseau, ni adresse Atlas."""
    for interdit in ("<script src", "<link", "fetch(", "XMLHttpRequest", "mongodb"):
        assert interdit not in PAGE


def test_page_est_un_formulaire():
    assert '<form id="formulaire"' in PAGE
    for action in ("Ajouter une règle", "Ajouter un produit", "Ajouter une substance", "Valider une règle"):
        assert action in PAGE


def test_nouvelle_regle_toujours_en_brouillon():
    """Seul le formulaire « Valider une règle » peut passer une règle en VALIDEE."""
    assert 'regle.statut = "BROUILLON";' in PAGE
    assert PAGE.count('statut = "VALIDEE"') == 1


def test_textes_jamais_injectes_en_html():
    assert "innerHTML" not in PAGE and "insertAdjacentHTML" not in PAGE


# ---- valider() JavaScript == valider() Python ------------------------------------------

NODE = shutil.which("node")
avec_node = pytest.mark.skipif(NODE is None, reason="Node.js absent")


def valider_js(d, tmp_path):
    code = re.search(r"// <validation>(.*?)// </validation>", PAGE, re.S).group(1)
    constantes = PAGE[PAGE.index("const GRAVITES"):PAGE.index("// <validation>")]
    script = tmp_path / "valider.js"
    script.write_text(constantes + code + "\nconst d = JSON.parse(require('fs').readFileSync("
                      "process.argv[2], 'utf8'));\nconsole.log(JSON.stringify(valider(d)));\n",
                      encoding="utf-8")
    donnees = tmp_path / "base.json"
    donnees.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    sortie = subprocess.run([NODE, str(script), str(donnees)], capture_output=True, check=True)
    return json.loads(sortie.stdout.decode("utf-8"))


def casser(modification):
    d = copy.deepcopy(JEU_TEST)
    modification(d)
    return d


CAS = {
    "jeu de test": lambda d: None,
    "date invalide": lambda d: d["meta"].update(date_mise_a_jour="22/12/2026"),
    "source sans libellé": lambda d: d["sources"].update(X={"libelle": ""}),
    "dci avec accent": lambda d: d["substances"][0].update(dci="warfarïne"),
    "classe absente de classes": lambda d: d["substances"][0].update(classe="autre"),
    "classes vide": lambda d: d["substances"][0].update(classes=[]),
    "classe en double": lambda d: d["substances"][0].update(classes=["avk", "avk"]),
    "type inconnu": lambda d: d["substances"][0].update(type="VITAMINE"),
    "documentee absente": lambda d: d["substances"][0].pop("documentee"),
    "dci en double": lambda d: d["substances"].append(copy.deepcopy(d["substances"][0])),
    "id produit mal formé": lambda d: d["produits"][0].update(id="X1"),
    "produit en double": lambda d: d["produits"].append(copy.deepcopy(d["produits"][0])),
    "synonymes absents": lambda d: d["produits"][0].pop("synonymes"),
    "substance inconnue": lambda d: d["produits"][0].update(substances=["inconnue"]),
    "classe inconnue": lambda d: d["regles"][0].update(elements=["warfarine", "classe:x"]),
    "un seul élément": lambda d: d["regles"][0].update(elements=["warfarine"]),
    "gravité inconnue": lambda d: d["regles"][0].update(gravite="GRAVE"),
    "statut inconnu": lambda d: d["regles"][0].update(statut="OK"),
    "source inconnue": lambda d: d["regles"][0].update(source="WIKI"),
    "conduite vide": lambda d: d["regles"][0].update(conduite=""),
    "page négative": lambda d: d["regles"][0].update(page=-1),
    "un seul niveau": lambda d: d["regles"][0].update(niveaux=[{"gravite": "PRECAUTION", "si": "x"}]),
    "niveau sans si": lambda d: d["regles"][0].update(
        niveaux=[{"gravite": "PRECAUTION", "si": ""}, {"gravite": "DECONSEILLEE", "si": "y"}]),
    "gravité pas la plus grave": lambda d: d["regles"][0].update(
        niveaux=[{"gravite": "CONTRE_INDICATION", "si": "x"}, {"gravite": "PRECAUTION", "si": "y"}]),
    "condition inconnue": lambda d: d["regles"][7].update(condition="FATIGUE"),
    "contre-indication sans élément": lambda d: d["regles"][7].pop("element"),
    "type de règle inconnu": lambda d: d["regles"][0].update(type="AUTRE"),
    "règle en double": lambda d: d["regles"].append(copy.deepcopy(d["regles"][0])),
    "section manquante": lambda d: d.pop("regles"),
}


@avec_node
@pytest.mark.parametrize("nom", CAS)
def test_memes_erreurs_que_python(nom, tmp_path):
    d = casser(CAS[nom])
    attendu = valider(d)
    assert (attendu == []) == (nom == "jeu de test")          # chaque cas casse vraiment la base
    assert valider_js(d, tmp_path) == attendu


@avec_node
def test_vraie_base_conforme(tmp_path):
    assert valider_js(BASE, tmp_path) == valider(BASE) == []


@avec_node
def test_cle_comme_la_base(tmp_path):
    """La clé calculée depuis un nom affiché suit le format des dci (minuscules, sans accents)."""
    code = re.search(r"function cle\(texte\) \{.*?\n\}", PAGE, re.S).group(0)
    script = tmp_path / "cle.js"
    noms = ["Acide acétylsalicylique", "Anti-inflammatoires non stéroïdiens", "  Ibuprofène  400 "]
    script.write_text(code + f"\nconsole.log(JSON.stringify({json.dumps(noms)}.map(cle)));",
                      encoding="utf-8")
    sortie = json.loads(subprocess.run([NODE, str(script)], capture_output=True, check=True).stdout)
    assert sortie == ["acide acetylsalicylique", "anti inflammatoires non steroidiens", "ibuprofene 400"]
