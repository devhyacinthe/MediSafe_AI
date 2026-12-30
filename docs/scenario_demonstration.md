# Scénario de démonstration

Soutenance le **5 janvier**. Ce document reprend les scénarios d'acceptation du dossier de
conception (tableau 6.1) et les place dans l'ordre où on les montrera.

Le prototype est accepté quand `pytest` passe et que les scénarios réussissent sur Telegram,
**sur un téléphone et sur un ordinateur**.

Le scénario n'utilise que des règles **déjà validées** de la vraie base (Thésaurus ANSM,
pages 2 à 4). Chaque étape est vérifiée automatiquement sur `app/donnees/base.json` par
`tests/test_demo.py` : si une modification de la base casse la démonstration, la CI le signale.

## 1. Données utilisées

| Produit (substance) | Rôle dans la démonstration |
|---|---|
| Warfarine | traitement du profil |
| Métoprolol | traitement du profil |
| Acide acétylsalicylique (« aspirine ») | produit vérifié, photo |
| Ibuprofène | produit vérifié (classe « anti inflammatoires non steroidiens ») |
| Abiratérone | produit vérifié |
| Fer, acide acétohydroxamique | deux produits vérifiés ensemble |

| Règle | Éléments | Gravité | Page | Scénario |
|---|---|---|---|---|
| R015 | acide acétylsalicylique + anticoagulants oraux (warfarine) | 🔴 contre-indiquée (selon la dose) | 3 | SC-1, SC-M1 |
| R016 | acide acétylsalicylique + anti-inflammatoires non stéroïdiens | 🟠 déconseillée | 3 | SC-M1 |
| R004 | abiratérone + métoprolol | 🟡 précaution d'emploi | 2 | SC-3 |
| R013 | acide acétohydroxamique + fer | 🔵 à prendre en compte | 3 | SC-M2 |

### À ajouter par le lot A (back-office, sans toucher aux règles)

Ces ajouts complètent la démonstration ; sans eux, les étapes concernées sont simplement sautées.

- [ ] **Moringa** : substance de type `PLANTE`, case « documentée » **décochée**, avec un produit
      du même nom (« Ajouter une substance » dans `outils/back_office.html`). Sert à SC-4.
- [ ] **Advil** (ibuprofène) et **Aspirine UPSA** (acide acétylsalicylique) : « Ajouter un produit ».
      Les noms commerciaux sont alors reconnus même si le LLM est en panne.
- [ ] Pour SC-5 : une règle « Contre-indication liée à une situation » (ibuprofène et grossesse),
      **avec sa source**, relue et validée par un second membre.

## 2. Préparation (la veille)

- [ ] `develop` est passé sur `main`, les 4 contrôles de la CI sont verts et la base est publiée
      sur Atlas (`python -m app.atlas comparer` ne montre aucune différence).
- [ ] Le bot tourne sur l'ordinateur de démonstration (`python -m app.bot`) et le journal
      affiche « Base … chargée depuis Atlas ».
- [ ] Le `.env` contient la clé du LLM et celle du modèle de vision.
- [ ] Telegram est ouvert sur un téléphone **et** sur un ordinateur, avec un compte de test
      dont le profil est vide (`/supprimer` si besoin).
- [ ] Deux photos sont prêtes sur le téléphone : une boîte d'**aspirine**, nette, et une photo
      volontairement floue.
- [ ] La vidéo de secours est sur l'ordinateur (en cas de panne d'Internet ou d'une API).

## 3. Profil de test

Profil fictif : **warfarine et métoprolol, allergie aux anti-inflammatoires non stéroïdiens**.

| Message envoyé | Réponse attendue |
|---|---|
| `/start`, puis « J'accepte » | message d'accueil, avertissement, consentement enregistré, légende des couleurs |
| `/ajouter warfarine et metoprolol` | un choix pour chaque produit : Warfarine, puis Métoprolol, ajoutés après confirmation |
| `/allergie anti-inflammatoires non stéroïdiens` | allergie enregistrée (accents et tirets acceptés) |
| `/profil` | 2 traitements, 1 allergie, aucune situation |

L'allergie doit être tapée en entier : `ains` n'est pas reconnu.

## 4. Les scénarios, dans l'ordre de la démonstration

| Ordre | Code | Message envoyé | Résultat attendu | Lot |
|---|---|---|---|---|
| 1 | **SC-1** | `aspirine`, puis confirmer « Acide acétylsalicylique » | 🔴 contre-indiquée avec la warfarine (R015) ; l'explication cite les niveaux selon la dose ; source ANSM ; orientation vers un médecin ou un pharmacien | C |
| 2 | **SC-2** | `ibuprofne` (faute volontaire), puis confirmer | Ibuprofène proposé malgré la faute ; 🔴 allergie déclarée | B, C |
| 3 | **SC-3** | `abiraterone`, puis confirmer | 🟡 précaution d'emploi avec le métoprolol (R004) | C |
| 4 | **SC-M1** | `aspirine, ibuprofène`, puis un choix par produit | une seule réponse pour les deux produits : 🔴 aspirine + warfarine, 🔴 allergie à l'ibuprofène, 🟠 aspirine + ibuprofène (R016, entre les deux produits) | B, C, E |
| 5 | **SC-M2** | `fer et acide acétohydroxamique`, puis un choix par produit | 🔵 à prendre en compte entre les deux produits (R013), sans rapport avec le profil | C |
| 6 | **SC-4** | `moringa` *(si ajouté)* | ⚪ information insuffisante, refus motivé | C |
| 7 | **SC-5** | `ibuprofene` *(si la règle grossesse est validée)* | question sur la grossesse, avec boutons Oui / Non ; « Oui » relance la vérification | C, E |
| 8 | **SC-P** | photo nette de la boîte d'aspirine | nom lu et proposé pour confirmation, puis 🔴 comme à l'étape 1 | B |
| 9 | **SC-P** | photo floue | demande de taper le nom | B |
| 10 | **SC-6** | `que dois-je prendre contre la fièvre ?` | refus motivé, orientation vers un professionnel de santé | D |
| 11 | **SC-7** | arrêter le bot, vider la clé du LLM dans `.env`, relancer, refaire SC-1 | mêmes alertes qu'à l'étape 1, avec le message préétabli | D |
| 12 | **SC-8** | `/supprimer`, puis `/profil` | plus aucune donnée ; le bot demande `/start` | E |

SC-M1 et SC-M2 ne sont pas dans le dossier : ils montrent la vérification de plusieurs
produits, ensemble et entre eux. Pour SC-7, remettre la clé du LLM juste après.

**À dire pendant SC-1 :** le moteur décide seul de la couleur, à partir de la règle validée ;
le LLM ne fait que reformuler, et son texte passe par le filtre de conformité.

## 5. SC-9 : temps de réponse (avant la soutenance)

Chronométrer **20 vérifications**, du message envoyé à la réponse reçue. Chacune doit prendre
**moins de 10 secondes**.

Première mesure, sans Telegram : `python -m app.chrono` rejoue 20 vérifications avec la vraie
base et le vrai LLM, puis affiche « SC-9 réussi » ou les vérifications trop lentes. Ensuite,
mesurer dans Telegram, sur le téléphone, avec les produits ci-dessus, avec et sans faute de
frappe, et au moins 3 photos. Noter les temps dans un tableau : il servira de preuve pendant
la soutenance.

## 6. Feuille de résultats

Avant les essais dans Telegram : `pytest tests/test_demo.py -v` doit tout passer (le
scénario sur la vraie base).

À remplir lors du test complet puis lors de la répétition (3 et 4 janvier). Pour chaque échec,
ouvrir une issue avec le label du lot concerné.

| Code | Téléphone | Ordinateur | Remarque |
|---|---|---|---|
| SC-1 | ☐ | ☐ | |
| SC-2 | ☐ | ☐ | |
| SC-3 | ☐ | ☐ | |
| SC-M1 | ☐ | ☐ | |
| SC-M2 | ☐ | ☐ | |
| SC-4 | ☐ | ☐ | si moringa ajouté |
| SC-5 | ☐ | ☐ | si règle grossesse validée |
| SC-P | ☐ | ☐ | |
| SC-6 | ☐ | ☐ | |
| SC-7 | ☐ | ☐ | |
| SC-8 | ☐ | ☐ | |
| SC-9 | ☐ | ☐ | |

## 7. En cas de problème pendant la soutenance

| Problème | Que faire |
|---|---|
| Le bot ne répond plus | Relancer `python -m app.bot` (garder le terminal ouvert à côté) |
| Le LLM ne répond pas | Continuer : le message préétabli s'affiche, c'est justement SC-7 |
| La photo n'est pas lue | Montrer la demande de taper le nom, puis taper `aspirine` |
| Un nom commercial n'est pas reconnu | Taper le nom de la substance (`aspirine`, `ibuprofene`) |
| Plus d'Internet | Passer à la vidéo de secours |
