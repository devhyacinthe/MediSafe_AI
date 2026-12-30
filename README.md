# MediSafe AI — prototype

Bot Telegram qui vérifie si un médicament, un complément ou une plante présente un
risque avec les traitements de l'utilisateur.
**Le moteur de règles décide des alertes.** Groq peut extraire le nom du médicament du
texte et reformuler le rapport du moteur en français simple, mais ne décide jamais des
risques ou des conduites à tenir ; un filtre de conformité vérifie chaque reformulation,
sinon le message préétabli est envoyé.
Quand `LLM_API_KEY` est renseignée, le texte soumis pour identifier un médicament est
transmis à Groq (modèle `openai/gpt-oss-120b` par défaut, `LLM_MODELE` pour en changer) ; le résultat est ensuite recherché
dans la base chargée. Sans clé, l'identification textuelle locale est utilisée.

> ⚠️ Prototype académique. `app/donnees/base.json` est un **extrait** du Thésaurus des
> interactions de l'ANSM (pages 2 à 5 et une partie des pages 121 à 159, voir `meta.avertissement`) :
> les autres interactions ne sont pas couvertes. Le moteur n'utilise que les règles relues et passées
> à `VALIDEE` ; les autres restent `BROUILLON`. N'utilisez que des profils fictifs.

## Démarrer

```bash
python -m venv .venv && source .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt
pytest                      # aucun échec
pip install ruff && ruff check .   # linter, comme la CI
python -m app.validation    # vérifie que la base respecte le format
cp .env.example .env        # renseigner TELEGRAM_BOT_TOKEN (créé avec @BotFather)
python -m app.bot
```

## Fichiers et lots

| Fichier | Lot | Rôle |
|---|---|---|
| `app/contrats.py` | commun | **formats d'échange** (base, profil, rapport) et constantes ; modifié seulement d'un commun accord |
| `app/donnees/schema_base.json` | A | format du fichier de base (JSON Schema ; autocomplétion dans VS Code) |
| `app/donnees/base.json` | A | base médicamenteuse (substances, produits, règles) |
| `app/validation.py` | A | contrôle du format et des références (`python -m app.validation`) |
| `app/donnees/extraction_thesaurus.json` | A | extraction brute du Thésaurus (format du lot A), source de la conversion ci-dessous |
| `outils/convertir_extraction.py` | A | ajoute l'extraction à `base.json` au format v2 ; règles inutilisables listées dans [docs/base_a_completer.md](docs/base_a_completer.md) |
| `outils/back_office.html` | A | **formulaire** pour remplir `base.json` (ouvrir dans Chrome ou Edge, sans serveur) : ajouter substances, produits, règles, valider une règle |
| `app/base.py` | A | lecture de la base, règles validées uniquement |
| `app/chrono.py` | F | mesure du temps de réponse (SC-9) : `python -m app.chrono` |
| `app/atlas.py` | F | publication de `base.json` sur MongoDB Atlas ; mode d'emploi : [docs/base_atlas.md](docs/base_atlas.md) |
| `app/identification.py`, `app/photo.py` | B | produit à partir du texte ou d'une photo |
| `app/moteur.py` | C | **moteur de règles** : profil + produit → rapport |
| `app/llm.py`, `app/conformite.py`, `app/messages.py` | D | reformulation, filtre, textes préétablis |
| `app/profils.py`, `app/bot.py` | E | consentement, profil, bot Telegram |
| `app/service.py`, `tests/test_contrats.py` | F | enchaînement et tests de contrat |
| `tests/donnees_test.json` | commun | jeu de test **figé** utilisé par tous les tests |

Chaque lot code et teste contre les formats de `app/contrats.py` et le jeu figé
`tests/donnees_test.json` : on peut avancer sans attendre les autres.

## Faire évoluer son lot

Les lots B à E sont développés et intégrés : `pytest` doit passer sans aucun échec ni
« xfailed ».

1. Garder le nom, les paramètres et le type de retour des fonctions : les autres lots les
   utilisent.
2. Toute correction s'accompagne d'un test dans le fichier de tests de son lot.
3. Le lot A enrichit `base.json` (règles relues → `VALIDEE`) et vérifie avec
   `python -m app.validation`.

| Lot | Fichiers | Tests |
|---|---|---|
| A | `app/donnees/base.json` (données seulement) | `python -m app.validation` |
| B | `identification.py`, `photo.py` | `test_identification.py`, `test_photo.py` |
| C | `moteur.py` | `test_moteur.py` |
| D | `llm.py`, `conformite.py` | `test_conformite_et_service.py` |
| E | `bot.py`, `profils.py` | `test_profils.py`, `test_allergies.py` |

## Ajouter des pages du Thésaurus (lot A)

`base.json` ne contient qu'**un seul** objet JSON, au format v2 décrit ci-dessous. Une extraction
dans un autre format ne se colle jamais dans `base.json` : elle se convertit.

```bash
# 1. mettre l'extraction (nouvelles pages comprises) dans app/donnees/extraction_thesaurus.json
python outils/convertir_extraction.py app/donnees/extraction_thesaurus.json
python -m app.validation        # « conforme »
pytest -q
```

Le script garde tout le contenu actuel (règles validées comprises), n'ajoute jamais deux fois
la même règle, et liste dans `docs/base_a_completer.md` les règles qu'il ne peut pas ajouter : le plus
souvent une classe (« classe:x ») dont on ne connaît aucune substance. Pour les ajouter, il faut donner
à chaque substance de la classe cette classe dans « classes », puis relancer le script.
Toute nouvelle règle est `BROUILLON` : relecture et validation avec `outils/back_office.html`.

## Format de la base (v2, adapté au Thésaurus ANSM)

Le contrat complet est [app/donnees/schema_base.json](app/donnees/schema_base.json) ;
`python -m app.validation` contrôle en plus les références entre sections.

```json
{
  "$schema": "./schema_base.json",
  "meta": {"version": "2026.12.22-pages-2-a-5", "date_mise_a_jour": "2026-12-22",
           "avertissement": "Extrait du Thésaurus ANSM (pages 2 à 5)…"},
  "sources": {"ANSM": {"libelle": "ANSM, Thésaurus des interactions médicamenteuses, août 2023",
                       "url": "https://ansm.sante.fr/…"}},
  "substances": [
    {"dci": "warfarine", "nom": "Warfarine", "classe": "antivitamines k",
     "classes": ["antivitamines k", "anticoagulants oraux"],
     "type": "MEDICAMENT", "documentee": true}
  ],
  "produits": [
    {"id": "P008", "nom": "Acide acétylsalicylique",
     "substances": ["acide acetylsalicylique"], "synonymes": ["Aspirine"],
     "dosage": "500 mg", "forme": "comprimé"}
  ],
  "regles": [
    {"id": "R015", "type": "INTERACTION",
     "elements": ["acide acetylsalicylique", "classe:anticoagulants oraux"],
     "gravite": "CONTRE_INDICATION",
     "niveaux": [{"gravite": "CONTRE_INDICATION", "si": "dose anti-inflammatoire…"},
                 {"gravite": "A_PRENDRE_EN_COMPTE", "si": "dose antiagrégante…"}],
     "explication": "…", "conduite": "…", "source": "ANSM", "page": 3,
     "statut": "BROUILLON"},
    {"id": "R100", "type": "CONTRE_INDICATION", "element": "classe:anti inflammatoires non steroidiens",
     "condition": "GROSSESSE", "gravite": "CONTRE_INDICATION",
     "explication": "…", "conduite": "…", "source": "ANSM", "statut": "VALIDEE"}
  ]
}
```

**Ce qui change par rapport à la v1 :**

| Champ | Règle |
|---|---|
| `substances[].classes` | **obligatoire** : toutes les classes du Thésaurus qui contiennent la substance (ex. la warfarine est un antivitamine K *et* un anticoagulant oral) |
| `substances[].classe` | classe principale (allergies, affichage) ; doit figurer dans `classes`. `"sans classe"` si aucune |
| `"classe:x"` dans une règle | vise toute substance dont `classes` contient `x` |
| `regles[].niveaux` | facultatif : quand la gravité dépend de la dose, d'un antécédent ou de l'indication. Au moins 2 niveaux, et `gravite` reprend **le plus grave** |
| `regles[].page` | facultatif : page du Thésaurus, pour la relecture |
| `meta.avertissement` | facultatif : limite de couverture de la base |

**Écriture des clés** (`dci`, classes, éléments) : minuscules, sans accents, mots séparés
par un espace (`acide acetylsalicylique`, `anti inflammatoires non steroidiens`).
Les noms affichés (`nom`, `synonymes`) gardent accents et majuscules.

**Valeurs possibles :**
- `type` d'une substance : `MEDICAMENT`, `COMPLEMENT`, `PLANTE` ;
- `gravite` : `CONTRE_INDICATION`, `DECONSEILLEE`, `PRECAUTION`, `A_PRENDRE_EN_COMPTE` ;
- `condition` : `GROSSESSE`, `ALLAITEMENT`, `INSUFFISANCE_RENALE`, `MOINS_DE_15_ANS` ;
- `statut` : `BROUILLON` (ignoré par le moteur) ou `VALIDEE` (utilisé).

Identifiants : `P001`, `P002`… pour les produits, `R001`, `R002`… pour les règles.

Le détail (sortie du moteur, profil) est dans [app/contrats.py](app/contrats.py) et au
chapitre 4 du dossier de conception du prototype.

## Commandes du bot

`/start` (consentement) · `/ajouter <nom>` · `/retirer <nom>` · `/allergie <nom>` ·
`/situation grossesse|allaitement|reins|enfant oui|non` · `/profil` · `/supprimer` · `/aide` — et tout autre texte lance
une vérification.

## Règles de travail

Commandes Git et pull requests : **[docs/guide_git.md](docs/guide_git.md)**.

1. Chacun travaille dans le ou les fichiers de son lot ; on ne modifie pas le fichier
   d'un autre lot sans l'en avertir.
2. Avant chaque fusion sur `develop` ou `main`, les 4 contrôles de la CI doivent être verts :
   - `tests` : `pytest` ;
   - `lint` : `ruff check .` (règles dans `ruff.toml` ; `ruff check --fix .` corrige l'ordre des imports) ;
   - `securite` : `bandit -r app -ll` (code) et `pip-audit -r requirements.txt` (dépendances) ;
   - `secrets` : gitleaks, aucune clé, aucun jeton ni aucune URI avec mot de passe dans les commits.
3. Jamais de donnée réelle ni de fichier `.env` dans le dépôt.
