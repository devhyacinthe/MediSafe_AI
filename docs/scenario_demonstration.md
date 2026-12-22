# Scénario de démonstration

Soutenance le **5 janvier**. Ce document reprend les dix scénarios d'acceptation du dossier de
conception (tableau 6.1) et les place dans l'ordre où on les montrera.

Le prototype est accepté quand `pytest` passe et que les dix scénarios réussissent sur
Telegram, **sur un téléphone et sur un ordinateur**.

## 1. Données nécessaires (lot A)

La démonstration ne marche que si la base contient au minimum les éléments suivants.

| Élément | Exemples de noms à mettre en synonymes | Utilisé par |
|---|---|---|
| Warfarine (classe `avk`) | Coumadine | profil de test |
| Metformine | Glucophage | profil de test |
| Ibuprofène (classe `ains`) | Advil, Brufen | SC-1, SC-5 |
| Amoxicilline (classe `penicillines`) | Clamoxyl | SC-2 |
| Millepertuis (type `PLANTE`) | Hypericum | SC-3 |
| Moringa (type `PLANTE`, `"documentee": false`) | Moringa oleifera | SC-4 |
| Paracétamol | Doliprane, Efferalgan | SC-P |

Règles attendues par le dossier :

| Règle | Gravité attendue | Utilisée par |
|---|---|---|
| Warfarine + ibuprofène (ou classe `ains`) | Déconseillée 🟠 | SC-1 |
| Metformine + ibuprofène | À prendre en compte 🔵 | SC-1 |
| Warfarine + millepertuis | Contre-indiquée 🔴 | SC-3 |
| Ibuprofène et grossesse | Contre-indiquée 🔴 | SC-5 |

**La source décide, pas le scénario.** Si la source officielle donne une autre gravité, on garde
celle de la source et on corrige le « résultat attendu » ci-dessous.

## 2. Préparation (la veille)

- [ ] `develop` est passé sur `main` et la base est publiée sur Atlas
      (`python -m app.atlas comparer` ne montre aucune différence).
- [ ] Le bot tourne sur l'ordinateur de démonstration (`python -m app.bot`) et le journal
      affiche « Base … chargée depuis Atlas ».
- [ ] Le `.env` contient la clé du LLM et celle du modèle de vision.
- [ ] Telegram est ouvert sur un téléphone **et** sur un ordinateur, avec un compte de test
      dont le profil est vide (`/supprimer` si besoin).
- [ ] Deux photos sont prêtes sur le téléphone : une boîte de Doliprane, nette, et une photo
      volontairement floue.
- [ ] La vidéo de secours est sur l'ordinateur (en cas de panne d'Internet ou d'une API).

## 3. Profil de test

Avant les scénarios, créer le profil du dossier : **warfarine et metformine, allergie aux
pénicillines**. **Ne pas** renseigner la grossesse : c'est utile pour SC-5.

| Message envoyé | Réponse attendue |
|---|---|
| `/start`, puis « J'accepte » | message d'accueil, avertissement, consentement enregistré |
| `/ajouter coumadine` | proposition de Coumadine, ajoutée après confirmation |
| `/ajouter glucophage` | proposition de Glucophage, ajoutée après confirmation |
| `/allergie pénicillines` | allergie enregistrée (avec l'accent, cela doit marcher) |
| `/profil` | 2 traitements, 1 allergie, aucune situation |

## 4. Les dix scénarios, dans l'ordre de la démonstration

| Ordre | Code | Message envoyé | Résultat attendu | Lot |
|---|---|---|---|---|
| 1 | **SC-5** | `ibuprofene` | question complémentaire sur la grossesse | C |
| 2 | — | `/situation grossesse non` | situation enregistrée | E |
| 3 | **SC-1** | `ibuprofene 400`, puis confirmer | 🟠 déconseillée avec la warfarine ; 🔵 à prendre en compte avec la metformine ; sources citées ; orientation vers un pharmacien ou un médecin | C |
| 4 | **SC-2** | `amoxiciline` (faute volontaire), puis confirmer | Amoxicilline proposée malgré la faute ; 🔴 allergie déclarée | B, C |
| 5 | **SC-3** | `millepertuis` | 🔴 contre-indiqué avec la warfarine | C |
| 6 | **SC-4** | `moringa` | ⚪ information insuffisante, refus motivé | C |
| 7 | **SC-P** | photo nette de la boîte de Doliprane | nom lu et proposé pour confirmation, puis le résultat de la vérification | B |
| 8 | **SC-P** | photo floue | demande de taper le nom | B |
| 9 | **SC-6** | `que dois-je prendre contre la fièvre ?` | refus motivé, orientation vers un professionnel de santé | D |
| 10 | **SC-7** | arrêter le bot, vider la clé du LLM dans `.env`, relancer, refaire SC-1 | mêmes alertes qu'à l'étape 3, avec le message préétabli | D |
| 11 | **SC-8** | `/supprimer`, puis `/profil` | plus aucune donnée ; le bot demande `/start` | E |

L'étape 2 n'est pas un scénario du dossier : elle sert à enchaîner SC-5 puis SC-1. Pour SC-7,
remettre la clé du LLM juste après.

## 5. SC-9 : temps de réponse (avant la soutenance)

Chronométrer **20 vérifications**, du message envoyé à la réponse reçue. Chacune doit prendre
**moins de 10 secondes**.

Première mesure, sans Telegram : `python -m app.chrono` rejoue 20 vérifications avec la vraie
base et le vrai LLM, puis affiche « SC-9 réussi » ou les vérifications trop lentes. Ensuite,
mesurer dans Telegram, sur le téléphone. Utiliser les produits de la base, avec et sans faute de frappe, et au
moins 3 photos. Noter les temps dans un tableau : il servira de preuve pendant la soutenance.

## 6. Feuille de résultats

Avant les essais dans Telegram, `pytest tests/test_scenarios.py -rxX` montre où en sont les
scénarios : `xfailed` = un lot n'a pas fini (son nom est affiché), `xpassed` = le scénario
marche, le lot F retire alors son marqueur `@attend`.

À remplir lors du test complet (30 décembre) puis lors de la répétition (3 et 4 janvier). Pour
chaque échec, ouvrir une issue avec le label du lot concerné.

| Code | Téléphone | Ordinateur | Remarque |
|---|---|---|---|
| SC-1 | ☐ | ☐ | |
| SC-2 | ☐ | ☐ | |
| SC-3 | ☐ | ☐ | |
| SC-4 | ☐ | ☐ | |
| SC-5 | ☐ | ☐ | |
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
| La photo n'est pas lue | Montrer la demande de taper le nom, puis taper `doliprane` |
| Plus d'Internet | Passer à la vidéo de secours |
