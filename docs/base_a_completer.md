# Base : règles à compléter (généré par outils/convertir_extraction.py)

Ne pas modifier à la main : relancer `python outils/convertir_extraction.py app/donnees/extraction_thesaurus.json`.

Ces règles de l'extraction ne sont **pas** dans `base.json`. La cause la plus fréquente : une classe (« classe:x ») dont aucune substance n'est connue. Le moteur ne peut appliquer une règle de classe que si l'on sait quelles substances en font partie : ajouter ces substances (avec la classe dans « classes ») puis relancer le script.

## Classes sans substance connue

| Classe | Règles concernées |
|---|---|
| `classe:inhibiteurs puissants cyp3a4` | 80 (R1378, R1425, R1445, R1453, R1454, R1455…) |
| `classe:estroprogestatifs contraceptifs` | 3 (R1276, R1421, R1629) |
| `classe:ains` | 3 (R1384, R1525, R1680) |
| `classe:antisecretoires h2` | 3 (R1442, R1563, R1610) |
| `classe:glucocorticoides` | 2 (R1280, R1555) |
| `classe:progestatifs contraceptifs` | 2 (R1302, R1431) |
| `classe:vinca alcaloides cytotoxiques` | 2 (R1313, R1519) |
| `classe:antagonistes canaux calciques` | 2 (R1318, R1457) |
| `classe:hormones thyroidiennes` | 2 (R1336, R1422) |
| `classe:imao irreversibles` | 2 (R1374, R1528) |
| `classe:diuretiques epargneurs potassium` | 2 (R1385, R1685) |
| `classe:gliptines` | 2 (R1389, R1406) |
| `classe:alcaloides ergot seigle vasoconstricteurs` | 2 (R1453, R1653) |
| `classe:imao b` | 2 (R1530, R1661) |
| `classe:beta bloquants` | 2 (R1539, R1671) |
| `classe:beta bloquants insuffisance cardiaque` | 2 (R1540, R1672) |
| `classe:anesthesiques volatils halogenes` | 2 (R1552, R1561) |
| `classe:substances torsades de pointes` | 2 (R1668, R1729) |
| `classe:medicaments hypotension orthostatique` | 2 (R1731, R1732) |
| `classe:globulines antilymphocytaires` | 1 (R1241) |
| `classe:androgenes` | 1 (R1260) |
| `classe:progestatifs non contraceptifs` | 1 (R1303) |
| `classe:antiarythmiques classe ia` | 1 (R1319) |
| `classe:estrogenes non contraceptifs` | 1 (R1333) |
| `classe:mineralocorticoides` | 1 (R1346) |
| `classe:alphabloquants visee urologique` | 1 (R1375) |
| `classe:antihypertenseurs alpha bloquants` | 1 (R1376) |
| `classe:antipurines` | 1 (R1380) |
| `classe:sulfamides hypoglycemiants` | 1 (R1397) |
| `classe:medicaments hemostase` | 1 (R1452) |
| `classe:antispasmodiques urinaires` | 1 (R1458) |
| `classe:corticoides metabolises` | 1 (R1467) |
| `classe:substrats a risque cyp3a4` | 1 (R1509) |
| `classe:antidepresseurs imipraminiques` | 1 (R1524) |
| `classe:imao a reversibles oxazolidinones bleu methylene` | 1 (R1529) |
| `classe:triptans` | 1 (R1535) |
| `classe:analogues somatostatine` | 1 (R1537) |
| `classe:beta 2 mimetiques` | 1 (R1538) |
| `classe:medicaments voie orale` | 1 (R1635) |
| `classe:neuroleptiques antiemetiques` | 1 (R1663) |
| `classe:neuroleptiques antipsychotiques` | 1 (R1664) |
| `classe:lincosanides` | 1 (R1675) |
| `classe:curares` | 1 (R1675) |
| `classe:diuretiques anse` | 1 (R1684) |
| `classe:diuretiques thiazidiques` | 1 (R1686) |
| `classe:neuroleptiques` | 1 (R1693) |
| `classe:alcaloides ergot seigle dopaminergiques` | 1 (R1711) |
| `classe:medicaments atteintes musculaires` | 1 (R1728) |
| `classe:autres medicaments atteintes musculaires` | 1 (R1728) |
| `classe:medicaments hypogonadisme masculin` | 1 (R1729) |
| `classe:medicaments syndrome serotoninergique` | 1 (R1730) |
| `classe:autres medicaments syndrome serotoninergique` | 1 (R1730) |
| `classe:medicaments abaissant pression arterielle` | 1 (R1732) |
| `classe:medicaments sevrage tabagique` | 1 (R1733) |
| `classe:traitements substitution nicotinique` | 1 (R1733) |

## Pages du Thésaurus absentes de l'extraction

page_010 à page_120 (non fournies), page_161 à page_200 (non fournies en JSON), page_260 à page_262 (manquantes dans le lot d'images)
