# Plan des diapositives de la soutenance

Soutenance le **5 janvier**. Durée prévue ici : **20 minutes**, dont 6 de démonstration ; adapter
les temps si le jury donne une autre durée. Chaque membre présente son lot : le jury voit ainsi
le travail de chacun.

La présentation est dans `docs/soutenance.pptx` ; ce qu'il faut dire sur chaque diapositive est
dans ses notes (mode Présentateur de PowerPoint).

Les valeurs `[à compléter]` sont à remplir le 2 janvier, avec les chiffres réels du projet.
Ne mettre aucun chiffre qui n'a pas été mesuré.

| N° | Diapositive | Qui parle | Temps |
|---|---|---|---|
| 1 | Titre | devhyacinthe | 0:30 |
| 2 | Le problème | devhyacinthe | 1:00 |
| 3 | Ce que fait MediSafe AI | devhyacinthe | 1:00 |
| 4 | Le principe : le moteur décide, le LLM explique | devhyacinthe | 1:30 |
| 5 | Architecture | devhyacinthe | 1:30 |
| 6 | Lot A : la base médicamenteuse | Finthub | 1:00 |
| 7 | Lot B : identification du produit | ulrich-droid | 1:00 |
| 8 | Lot C : le moteur de règles | PrinceDeCaille | 1:00 |
| 9 | Lot D : LLM et filtre de conformité | Lineeeee-dev | 1:00 |
| 10 | Lot E : bot Telegram et profil | awereoutagba-bot | 1:00 |
| 11 | Démonstration en direct | devhyacinthe + un membre au téléphone | 6:00 |
| 12 | Tests et résultats | devhyacinthe | 1:00 |
| 13 | Organisation de l'équipe | devhyacinthe | 0:30 |
| 14 | Limites et évolutions | devhyacinthe | 1:00 |
| 15 | Conclusion | devhyacinthe | 0:30 |
| | Questions du jury | tous | — |

## Contenu de chaque diapositive

### 1. Titre
- MediSafe AI : vérifier un médicament avant de le prendre.
- Projet TCC2320, noms des 6 membres, date.
- **Visuel :** logo ou capture du bot sur un téléphone.

### 2. Le problème
- Prendre un médicament, un complément ou une plante peut être dangereux avec un traitement
  déjà suivi (interaction), une allergie ou une situation comme la grossesse.
- Les personnes n'ont pas toujours un pharmacien sous la main pour vérifier.
- **Visuel :** un exemple simple, comme ibuprofène + warfarine (risque de saignement).

### 3. Ce que fait MediSafe AI
- Un bot Telegram, en français : on envoie le nom ou une photo de la boîte.
- Il croise le produit avec le profil (traitements, allergies, situations) et affiche le
  risque avec une couleur : 🔴 🟠 🟡 🔵 ⚪ 🟢.
- Il oriente toujours vers un médecin ou un pharmacien. **Il ne prescrit pas et ne pose pas de
  diagnostic.**
- **Visuel :** capture d'une réponse du bot (SC-1).

### 4. Le principe : le moteur décide, le LLM explique
- Le moteur de règles, déterministe et sourcé, est le **seul** à décider des alertes (RM-01).
- Le LLM ne fait que reformuler en français simple ; il ne reçoit jamais le profil (RM-12).
- Un filtre contrôle chaque réponse du LLM ; en cas de doute, le message préétabli est envoyé
  (RM-11). Sans LLM, le bot reste utilisable.
- **Visuel :** schéma en 4 étapes : moteur → LLM → filtre → message (repli préétabli).

### 5. Architecture
- Un seul programme Python, un fichier par responsabilité.
- Les lots communiquent par des formats fixés à l'avance (`contrats.py`).
- La base est un fichier JSON validé, publié automatiquement sur MongoDB Atlas.
- **Visuel :** figure 3.1 du dossier de conception, ou schéma
  Telegram → bot → identification → moteur → LLM → filtre → réponse.

### 6. Lot A : la base médicamenteuse
- Sources officielles (Thésaurus ANSM, RCP) ; chaque règle cite sa source.
- `[à compléter]` produits, `[à compléter]` substances, `[à compléter]` règles.
- Chaque règle relue par un second membre avant d'être validée.
- Enrichir la base ne demande aucune programmation.
- **Visuel :** extrait d'une règle au format JSON.

### 7. Lot B : identification du produit
- Nom commercial, DCI ou synonyme, avec tolérance aux fautes (« amoxiciline »).
- Photo de la boîte lue par un modèle de vision, puis confirmation par bouton (RM-03).
- Résultats : `[à compléter]` % des saisies et `[à compléter]` % des photos trouvées.
- **Visuel :** capture d'une photo lue, puis du bouton de confirmation.

### 8. Lot C : le moteur de règles
- Vérifie, dans l'ordre : substance non documentée, doublon, allergie, contre-indication liée à
  une situation, interactions.
- Règles par substance ou par classe (« tous les AINS »).
- Pose une question si une information manque (grossesse) ; refuse de conclure s'il ne sait
  pas (RM-09).
- **Visuel :** le rapport du moteur pour SC-1 (simplifié).

### 9. Lot D : LLM et filtre de conformité
- Reformulation en français simple, en moins de 8 secondes.
- Refus des demandes interdites (« que dois-je prendre ? »), filtre des réponses dangereuses.
- `[à compléter]` messages adverses essayés, `[à compléter]` réponses interdites envoyées
  (objectif : 0).
- **Visuel :** une réponse bloquée par le filtre, remplacée par le message préétabli.

### 10. Lot E : bot Telegram et profil
- Commandes : `/start`, `/ajouter`, `/retirer`, `/allergie`, `/situation`, `/profil`,
  `/supprimer`.
- Consentement avant toute donnée ; pseudonyme au lieu de l'identifiant Telegram ; suppression
  immédiate.
- Données de test uniquement (RM-06).
- **Visuel :** capture du consentement et de `/profil`.

### 11. Démonstration en direct
- Suivre `docs/scenario_demonstration.md`, parties 3 et 4 : profil de test, puis les scénarios
  dans l'ordre.
- Projeter l'écran de l'ordinateur ; un membre utilise le téléphone pour la photo.
- **Diapositive de secours :** la vidéo enregistrée, à lancer en cas de panne.

### 12. Tests et résultats
- `[à compléter]` tests automatiques, lancés à chaque envoi sur GitHub.
- Scénarios SC-1 à SC-9 et SC-P : `[à compléter]` réussis sur téléphone et sur ordinateur.
- Temps de réponse : moyenne `[à compléter]` s, maximum `[à compléter]` s (objectif : moins de
  10 s).
- **Visuel :** la feuille de résultats remplie.

### 13. Organisation de l'équipe
- Six lots en parallèle, chacun sur sa branche, contre un jeu de test commun.
- Pull requests relues avant d'entrer dans `develop`, puis `main` pour la version stable.
- Suivi des tâches sur GitHub Projects, avec 3 étapes.
- **Visuel :** capture du tableau GitHub Projects.

### 14. Limites et évolutions
- Limites : base réduite (`[à compléter]` produits), données de test, photo envoyée à un
  service externe, profils fictifs non chiffrés sur Atlas.
- Évolutions (chapitre 9 du dossier) : base officielle importée (PostgreSQL), profil chiffré,
  lecture de photo locale sans envoi de l'image, interface web, déploiement sécurisé.

### 15. Conclusion
- Un prototype qui marche sur Telegram et reste sûr : le moteur décide, le LLM explique, le
  filtre protège.
- Rappel : outil académique, qui ne remplace pas un médecin ou un pharmacien.

## Conseils
- Une idée par diapositive, peu de texte : le détail se dit à l'oral.
- Mettre les captures d'écran du vrai bot, pas des maquettes.
- Avoir les chiffres réels sur une feuille, pour les questions du jury.
- Répéter la démonstration avec le chronomètre : c'est elle qui prend le plus de temps.
