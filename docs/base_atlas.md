# La base médicamenteuse et MongoDB Atlas

```
base.json  ->  pull request relue  ->  develop  ->  main  ->  tests  ->  Atlas  ->  bot
 (lot A)         (second membre)          (responsable)     (automatique)      (au démarrage)
```

On n'écrit **jamais** directement dans Atlas : la prochaine publication remplace tout par le
contenu de `app/donnees/base.json`.

## 1. Lot A : ajouter des données

Vous ne modifiez qu'un fichier, `app/donnees/base.json`. Ni code, ni compte Atlas.

1. Se placer sur la branche `lot-a-base` et la mettre à jour ([guide Git](guide_git.md), étape 2).
2. Ajouter les données, **dans cet ordre** (modèles ci-dessous) : source, substance, produit,
   règle. VS Code propose les champs et souligne les erreurs.
3. Mettre à jour `meta.version` et `meta.date_mise_a_jour`.
4. Contrôler : `python -m app.validation` doit afficher « conforme ».
5. Envoyer et ouvrir une pull request ([guide Git](guide_git.md), étapes 3 et 4).

La pull request va vers `develop`. Atlas est mis à jour automatiquement plus tard, quand le
responsable fusionne `develop` sur `main`.

### Modèles à copier

Les valeurs entre `<…>` sont à remplacer à partir de la source consultée. La base part
vide : le premier produit est `P001`, la première règle `R001`. Pour voir des exemples
complets, ouvrez `tests/donnees_test.json` (jeu fictif réservé aux tests, à ne pas copier
dans la base).

Substance, dans `"substances"` :

```json
{"dci": "<minuscules sans accents>", "nom": "<Nom lisible>", "classe": "<famille principale>",
 "classes": ["<famille principale>", "<autre famille du Thésaurus>"],
 "type": "MEDICAMENT", "documentee": true}
```

`classes` liste toutes les familles du Thésaurus qui contiennent la substance, dont
`classe`. Une règle `classe:x` vise toutes les substances qui ont `x` dans `classes`.

Produit, dans `"produits"` :

```json
{"id": "P<numéro suivant>", "nom": "<Nom et dosage>", "substances": ["<dci>"],
 "synonymes": ["<autre nom>"], "dosage": "<500 mg>", "forme": "<comprimé>"}
```

Interaction, dans `"regles"` :

```json
{"id": "R<numéro suivant>", "type": "INTERACTION", "elements": ["<dci>", "classe:<famille>"],
 "gravite": "<niveau>", "explication": "<risque, en français simple>",
 "conduite": "<orientation vers un médecin ou un pharmacien>",
 "source": "ANSM", "page": <page du Thésaurus>, "statut": "BROUILLON"}
```

`page` est facultatif : il aide la relecture. Quand le Thésaurus donne plusieurs niveaux
selon la dose, un antécédent ou l'indication, ajouter `niveaux` (au moins 2) et mettre dans
`gravite` le plus grave :

```json
"niveaux": [{"gravite": "CONTRE_INDICATION", "si": "<condition, en français>"},
            {"gravite": "DECONSEILLEE", "si": "<autre condition>"}]
```

Contre-indication liée à une situation, dans `"regles"` :

```json
{"id": "R<numéro suivant>", "type": "CONTRE_INDICATION", "element": "<dci ou classe:famille>",
 "condition": "<situation>", "gravite": "<niveau>", "explication": "<risque>",
 "conduite": "<orientation>", "source": "RCP", "statut": "BROUILLON"}
```

| Champ | Valeurs possibles |
|---|---|
| `type` (substance) | `MEDICAMENT`, `COMPLEMENT`, `PLANTE` |
| `gravite` | `CONTRE_INDICATION`, `DECONSEILLEE`, `PRECAUTION`, `A_PRENDRE_EN_COMPTE` |
| `condition` | `GROSSESSE`, `ALLAITEMENT`, `INSUFFISANCE_RENALE`, `MOINS_DE_15_ANS` |
| `statut` | `BROUILLON`, puis `VALIDEE` |

### À retenir

- Une règle en `BROUILLON` est publiée mais **ignorée par le moteur**. Elle passe à `VALIDEE`
  quand un second membre a vérifié sa source.
- Substance sans données fiables : `"documentee": false`. Le bot refuse alors de conclure.
- Ne jamais réutiliser l'identifiant d'un produit ou d'une règle supprimé.
- Ni posologie ni médicament de remplacement dans `conduite`.

## 2. Lot F : mise en place, une seule fois

1. Sur <https://cloud.mongodb.com>, créer un projet `MediSafe` et un cluster gratuit (M0).
2. **Database Access** : créer deux utilisateurs, avec des mots de passe générés par Atlas.

   | Utilisateur | Droit sur la base `medisafe` | Où va son adresse |
   |---|---|---|
   | `medisafe_publication` | `readWrite` | secret GitHub uniquement |
   | `medisafe_lecture` | `read` | `.env` de chaque membre |
   | `medisafe_profils` | `readWrite` sur la base **`medisafe_profils`** seulement (Specific Privileges) | `.env` de la machine qui lance le bot (`MONGODB_PROFILS_URI`) |

3. **Network Access** : autoriser `0.0.0.0/0`. Les adresses de GitHub Actions et des membres
   changent ; l'accès repose donc sur les mots de passe. C'est acceptable ici car c'est un prototype : la base
   médicamenteuse est publique et les profils (base `medisafe_profils`) sont **fictifs**.
   Ne jamais y enregistrer le profil d'un vrai patient.
4. **Connect > Drivers > Python** : copier l'adresse `mongodb+srv://…` et y placer
   l'utilisateur et son mot de passe.
5. Sur GitHub, **Settings > Secrets and variables > Actions** : créer le secret
   `MONGODB_URI_PUBLICATION` avec l'adresse de `medisafe_publication`.
6. Dans son `.env` : `MONGODB_URI=` suivi de l'adresse de `medisafe_lecture`. Sur la machine
   qui lance le bot, ajouter aussi `MONGODB_PROFILS_URI=` suivi de l'adresse de
   `medisafe_profils` (la base et la collection `profils` sont créées au premier profil).
7. Vérifier la connexion : `python -m app.atlas comparer`. Au premier essai, tous les éléments
   sont marqués `+`, car Atlas est vide.
8. Première publication : fusionner sur `main`, ou relancer le workflow `tests` de `main`.

## 3. Contrôler au quotidien

- `python -m app.atlas comparer` montre ce qui sépare le `base.json` local d'Atlas
  (`+` ajouté, `-` retiré, `~` modifié). La commande n'écrit rien.
- Le bot lit Atlas **à son démarrage** : le relancer après une publication. Le journal indique
  « Base … chargée depuis Atlas ».
- Si Atlas est injoignable, le bot démarre avec le `base.json` du dépôt et l'écrit dans le
  journal. Si la base publiée est vide ou non conforme, il refuse de démarrer.

Requêtes utiles dans l'interface d'Atlas (**Browse Collections**, champ *Filter*) :

| Collection | Filtre | Résultat |
|---|---|---|
| `regles` | `{"statut": "BROUILLON"}` | règles à relire |
| `regles` | `{"elements": {"$in": ["warfarine", "classe:avk"]}}` | interactions de la warfarine |
| `produits` | `{"substances": "ibuprofene"}` | produits contenant de l'ibuprofène |
| `substances` | `{"documentee": false}` | substances non documentées |
