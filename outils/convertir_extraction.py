"""Ajoute une extraction du Thésaurus (format du lot A) à app/donnees/base.json (format v2).

Utilisation (depuis la racine du dépôt) :
    python outils/convertir_extraction.py app/donnees/extraction_thesaurus.json

Ce que fait la conversion :
- clés au format de la base : minuscules, sans accents, mots séparés par un espace
  (« substance:acide_fusidique » -> « acide fusidique », « classe:ains » reste une classe) ;
- gravité « PRECAUTION_EMPLOI » -> « PRECAUTION » ; « page_121.jpg » -> 121 ;
- une « CONTRE_INDICATION » entre deux éléments est une INTERACTION de gravité
  CONTRE_INDICATION (les contre-indications liées à une situation ont un autre format) ;
- une règle à 3 éléments (A + B + C) devient deux règles A + B et A + C ;
- la « conduite » du Thésaurus s'adresse aux professionnels (doses, dosages) : elle est
  remplacée par une conduite pour le patient, selon la gravité ; si la gravité dépend du
  médicament exact (« condition »), l'explication renvoie à la page du Thésaurus ;
- chaque nouvelle substance reçoit un produit du même nom (P...).

Ce qui est conservé : tout le contenu actuel de base.json (règles VALIDEE comprises).
Une règle déjà présente (mêmes éléments, même gravité, même explication) n'est pas ajoutée :
relancer le script ne crée pas de doublon.

Ce qui est écarté (liste dans docs/base_a_completer.md) : les règles dont une classe n'a
aucune substance connue (le moteur ne pourrait jamais les appliquer), et les doublons.
Toute nouvelle règle est BROUILLON : à relire puis valider (outils/back_office.html).
"""
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.validation import valider  # noqa: E402

BASE = RACINE / "app" / "donnees" / "base.json"
RAPPORT = RACINE / "docs" / "base_a_completer.md"

GRAVITES = {"PRECAUTION_EMPLOI": "PRECAUTION", "PRECAUTION": "PRECAUTION",
            "CONTRE_INDICATION": "CONTRE_INDICATION", "DECONSEILLEE": "DECONSEILLEE",
            "A_PRENDRE_EN_COMPTE": "A_PRENDRE_EN_COMPTE"}
# Conduite pour le patient, selon la gravité (mêmes formulations que les pages 2 à 5).
CONDUITES = {
    "CONTRE_INDICATION": "Ne pas associer sans avis médical : consulter un médecin ou un pharmacien.",
    "DECONSEILLEE": "Demander l'avis d'un médecin ou d'un pharmacien avant toute association.",
    "PRECAUTION": "Demander l'avis d'un médecin ou d'un pharmacien : une surveillance peut être "
                  "nécessaire et le traitement peut devoir être adapté par le médecin.",
    "A_PRENDRE_EN_COMPTE": "Signaler cette association à un médecin ou à un pharmacien.",
}
# Plantes et aliments cités par le Thésaurus (les autres substances sont des médicaments).
PLANTES = {"millepertuis", "pamplemousse"}
# Coquilles de l'extraction.
CORRECTIONS = {"baclifene baclofene": "baclofene"}
# Même classe sous deux noms (nom dans les règles -> nom donné aux substances).
SYNONYMES_CLASSE = {
    "inhibiteurs proteases boostes ritonavir": "ip boostes ritonavir",
    "inhibiteurs tyrosine kinases metabolises": "itk metabolises",
}


def cle(texte):
    t = unicodedata.normalize("NFD", str(texte)).encode("ascii", "ignore").decode().lower()
    t = " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())
    return CORRECTIONS.get(t, t)


def element(e):
    if e.startswith("classe:"):
        return "classe:" + cle(e[len("classe:"):])
    return cle(e.removeprefix("substance:"))


def page(valeur):
    m = re.search(r"\d+", str(valeur))
    return int(m.group()) if m else None


def lire_extraction(chemin):
    """L'extraction ; si le fichier contient plusieurs objets JSON collés, le dernier."""
    texte, decodeur, objets, i = Path(chemin).read_text(encoding="utf-8"), json.JSONDecoder(), [], 0
    while i < len(texte):
        if texte[i].isspace():
            i += 1
            continue
        objet, i = decodeur.raw_decode(texte, i)
        objets.append(objet)
    return objets[-1]


def plages(nombres):
    """[2, 3, 4, 5, 10, 12, 13] -> « 2 à 5, 10, 12 à 13 »."""
    n = sorted(set(nombres))
    morceaux, debut, precedent = [], n[0], n[0]
    for x in n[1:]:
        if x != precedent + 1:
            morceaux.append((debut, precedent))
            debut = x
        precedent = x
    morceaux.append((debut, precedent))
    return ", ".join(str(a) if a == b else f"{a} à {b}" for a, b in morceaux)


def convertir(extraction, base):
    """Renvoie (nouvelle base, écartées, doublons) ; écartées = [(règle d'origine, motif)]."""
    base = json.loads(json.dumps(base))                       # copie : base d'origine intacte
    base["sources"].update({k: {"libelle": v["libelle"], **({"url": v["url"]} if v.get("url") else {})}
                            for k, v in extraction.get("sources", {}).items() if k not in base["sources"]})
    substances = {s["dci"]: s for s in base["substances"]}

    # 1. Substances : nouvelles ajoutées, classes des existantes complétées.
    for s in extraction["substances"]:
        dci = cle(s["dci"])
        classe = cle(s["classe"]) if s.get("classe") else None
        classes = [c for c in (classe, SYNONYMES_CLASSE.get(classe)) if c]
        classes += [k for k, v in SYNONYMES_CLASSE.items() if v == classe]
        if dci in substances:
            sub = substances[dci]
            sub["classes"] += [c for c in classes if c not in sub["classes"]]
            continue
        substances[dci] = {"dci": dci, "nom": s["nom"], "classe": classe or dci,
                           "classes": list(dict.fromkeys(classes or [dci])),
                           "type": "PLANTE" if dci in PLANTES else "MEDICAMENT", "documentee": True}
    # Substance citée seulement dans une règle : ajoutée (nom sans accents, à corriger si besoin).
    for r in extraction["regles"]:
        for e in map(element, r["elements"]):
            if not e.startswith("classe:") and e not in substances:
                substances[e] = {"dci": e, "nom": e.capitalize(), "classe": e, "classes": [e],
                                 "type": "PLANTE" if e in PLANTES else "MEDICAMENT", "documentee": True}
    connues = set(substances)
    membres = {c for s in substances.values() for c in s["classes"]}

    # 2. Règles.
    deja = {(frozenset(r["elements"]), r["gravite"], r["explication"])
            for r in base["regles"] if r["type"] == "INTERACTION"}
    ids = {r["id"] for r in base["regles"]}
    numero = max(int(re.sub(r"\D", "", i) or 0) for i in ids | {r["id"] for r in extraction["regles"]})
    nouvelles, ecartees, doublons = [], [], 0
    for r in extraction["regles"]:
        elements = [element(e) for e in r["elements"]]
        gravite = GRAVITES.get(r["gravite"])
        if gravite is None:
            ecartees.append((r, f"gravité inconnue {r['gravite']}"))
            continue
        absents = [e for e in elements if (e[7:] not in membres if e.startswith("classe:") else e not in connues)]
        if absents:
            ecartees.append((r, "aucune substance connue pour " + ", ".join(absents)))
            continue
        explication = r["explication"].strip()
        if r.get("condition"):
            explication += (f" La gravité dépend du médicament exact : voir la page {page(r['page'])} "
                            "du Thésaurus ANSM.")
        for j, autre in enumerate(elements[1:]):
            paire = [elements[0], autre]
            if (frozenset(paire), gravite, explication) in deja:
                doublons += 1                             # déjà dans la base ou en double
                continue
            if j == 0 and r["id"] not in ids:
                ident = r["id"]
            else:
                numero += 1
                ident = f"R{numero:03d}"
            ids.add(ident)
            deja.add((frozenset(paire), gravite, explication))
            regle = {"id": ident, "type": "INTERACTION", "elements": paire, "gravite": gravite,
                     "explication": explication, "conduite": CONDUITES[gravite],
                     "source": r.get("source") or "ANSM", "statut": "BROUILLON"}
            if page(r.get("page")):
                regle["page"] = page(r["page"])
            nouvelles.append(regle)

    # 3. Un produit par nouvelle substance.
    avec_produit = {d for p in base["produits"] for d in p["substances"] if len(p["substances"]) == 1}
    numero_p = max([int(p["id"][1:]) for p in base["produits"]] or [0])
    for dci in sorted(connues - avec_produit):
        numero_p += 1
        base["produits"].append({"id": f"P{numero_p:03d}", "nom": substances[dci]["nom"],
                                 "substances": [dci], "synonymes": []})

    base["substances"] = sorted(substances.values(), key=lambda s: s["dci"])
    base["regles"] += nouvelles
    if not nouvelles:                                     # rien de neuf : même version
        return base, ecartees, doublons
    pages = [r["page"] for r in base["regles"] if r.get("page")]
    base["meta"].update({
        "version": f"{date.today():%Y.%m.%d}-pages-{min(pages)}-a-{max(pages)}",
        "date_mise_a_jour": f"{date.today():%Y-%m-%d}",
        "avertissement": (f"Extrait du Thésaurus ANSM (pages {plages(pages)}) : les autres interactions "
                          "ne sont pas couvertes. Seules les règles relues et validées sont utilisées."),
    })
    return base, ecartees, doublons


def ecrire_rapport(ecartees, extraction):
    lignes = ["# Base : règles à compléter (généré par outils/convertir_extraction.py)", "",
              "Ne pas modifier à la main : relancer `python outils/convertir_extraction.py "
              "app/donnees/extraction_thesaurus.json`.", "",
              "Ces règles de l'extraction ne sont **pas** dans `base.json`. La cause la plus fréquente : "
              "une classe (« classe:x ») dont aucune substance n'est connue. Le moteur ne peut appliquer une "
              "règle de classe que si l'on sait quelles substances en font partie : ajouter ces substances "
              "(avec la classe dans « classes ») puis relancer le script.", ""]
    manques = {}
    for r, motif in ecartees:
        if motif.startswith("aucune substance connue pour "):
            for c in motif.removeprefix("aucune substance connue pour ").split(", "):
                manques.setdefault(c, []).append(r["id"])
    if manques:
        lignes += ["## Classes sans substance connue", "", "| Classe | Règles concernées |", "|---|---|"]
        lignes += [f"| `{c}` | {len(v)} ({', '.join(v[:6])}{'…' if len(v) > 6 else ''}) |"
                   for c, v in sorted(manques.items(), key=lambda x: -len(x[1]))]
    autres = [(r, m) for r, m in ecartees if not m.startswith("aucune substance")]
    if autres:
        lignes += ["", "## Autres règles écartées", ""]
        lignes += [f"- {r['id']} (page {page(r.get('page'))}) : {m}" for r, m in autres]
    lacunes = extraction.get("meta", {}).get("lacunes_constatees", {})
    if lacunes.get("pages_absentes_dans_fichiers_et_session"):
        lignes += ["", "## Pages du Thésaurus absentes de l'extraction", "",
                   ", ".join(map(str, lacunes["pages_absentes_dans_fichiers_et_session"]))]
    RAPPORT.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def main(chemin):
    extraction = lire_extraction(chemin)
    base = json.loads(BASE.read_text(encoding="utf-8"))
    nouvelle, ecartees, doublons = convertir(extraction, base)
    if erreurs := valider(nouvelle):
        print("Base invalide, rien n'est écrit :", *erreurs[:20], sep="\n- ")
        return 1
    BASE.write_text(json.dumps(nouvelle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ecrire_rapport(ecartees, extraction)
    ajout = len(nouvelle["regles"]) - len(base["regles"])
    print(f"{ajout} règles ajoutées (BROUILLON), {doublons} déjà présentes ou en double, "
          f"{len(ecartees)} écartées (voir docs/{RAPPORT.name}).")
    print(f"Base : {len(nouvelle['substances'])} substances, {len(nouvelle['produits'])} produits, "
          f"{len(nouvelle['regles'])} règles. Version {nouvelle['meta']['version']}.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
