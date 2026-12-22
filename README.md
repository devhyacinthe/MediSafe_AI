# MediSafe AI — prototype

Bot Telegram qui vérifie si un médicament, un complément ou une plante présente un
risque avec les traitements de l'utilisateur.
**Le moteur de règles décide des alertes.** Groq peut extraire le nom du médicament du
texte, mais ne décide jamais des risques ou des conduites à tenir. Les réponses restent
préétablies ; leur reformulation par un LLM n'est pas encore implémentée.
Quand `LLM_API_KEY` est renseignée, le texte soumis pour identifier un médicament est
transmis à Groq (modèle `openai/gpt-oss-120b` par défaut, `LLM_MODELE` pour en changer) ; le résultat est ensuite recherché
dans la base chargée. Sans clé, l'identification textuelle locale est utilisée.

> ⚠️ Prototype académique. `app/donnees/base.json` part **vide** : le lot A la remplit
> à partir de sources officielles. Tant qu'elle est vide, le bot ne reconnaît aucun
> produit. N'utilisez que des profils de test.

## Démarrer

```bash
python -m venv .venv && source .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt
pytest                      # aucun échec ; « xfailed » = reste à développer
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

## Développer son lot

Les fichiers des lots B à E sont des **versions minimales** : le bot démarre, mais le moteur
répond toujours « information insuffisante ». En tête de chaque fichier, la partie
« À DÉVELOPPER » dit ce qui est attendu.

1. Garder le nom, les paramètres et le type de retour des fonctions : les autres lots les
   utilisent.
2. Voir ce qui manque : `pytest tests/test_moteur.py --runxfail` (avec les tests de son lot).
3. Une fois la fonction écrite, retirer `@a_faire` au-dessus de ses tests.

`pytest -rx --tb=no` donne l'avancement de tous les lots : la liste des tests encore en attente.

| Lot | À développer | Tests |
|---|---|---|
| A | `app/donnees/base.json` (données seulement) | `python -m app.validation` |
| B | `identification.py`, `photo.py` | `test_identification.py`, `test_photo.py` |
| C | `moteur.py` | `test_moteur.py` |
| D | `llm.py`, `conformite.py` | `test_conformite_et_service.py` |
| E | `bot.py`, `profils.py` | `test_profils.py`, `test_allergies.py` |

## Format de la base (résumé)

```json
{
  "meta":    {"version": "2027.01.10", "date_mise_a_jour": "2027-01-10"},
  "sources": {"ANSM": {"libelle": "ANSM, Thésaurus des interactions", "url": "https://…"}},
  "substances": [{"dci": "ibuprofene", "nom": "Ibuprofène", "classe": "ains",
                  "classes": ["ains"], "type": "MEDICAMENT", "documentee": true}],
  "produits": [{"id": "P003", "nom": "Ibuprofène 400 mg", "substances": ["ibuprofene"],
                "synonymes": ["advil", "brufen"], "dosage": "400 mg", "forme": "comprimé"}],
  "regles": [
    {"id": "R001", "type": "INTERACTION", "elements": ["warfarine", "classe:ains"],
     "gravite": "DECONSEILLEE", "explication": "…", "conduite": "…",
     "source": "ANSM", "statut": "VALIDEE"},
    {"id": "R002", "type": "CONTRE_INDICATION", "element": "ibuprofene",
     "condition": "GROSSESSE", "gravite": "CONTRE_INDICATION", "explication": "…",
     "conduite": "…", "source": "RCP", "statut": "VALIDEE"}
  ]
}
```

Le détail (types, champs obligatoires, sortie du moteur) est au chapitre 4 du dossier
de conception du prototype.

## Commandes du bot

`/start` (consentement) · `/ajouter <nom>` · `/retirer <nom>` · `/allergie <nom>` ·
`/situation grossesse|allaitement|reins|enfant oui|non` · `/profil` · `/supprimer` · `/aide` — et tout autre texte lance
une vérification.

## Règles de travail

Commandes Git et pull requests : **[docs/guide_git.md](docs/guide_git.md)**.

1. Chacun travaille dans le ou les fichiers de son lot ; on ne modifie pas le fichier
   d'un autre lot sans l'en avertir.
2. `pytest` doit passer avant chaque fusion sur `develop` ou `main`.
3. Jamais de donnée réelle ni de fichier `.env` dans le dépôt.
