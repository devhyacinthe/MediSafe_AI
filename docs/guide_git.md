# Guide Git de l'équipe

```
branche du lot  --pull request-->  develop  --pull request-->  main
  (chacun)                     (travail commun)            (version stable)
```

- **La branche de son lot** : chacun y travaille.
- **`develop`** : le travail validé de tous les lots. Les pull requests des lots vont ici.
- **`main`** : la version stable, celle de la démonstration. Seul le responsable y fusionne
  `develop`.

Personne ne pousse directement sur `develop` ni sur `main` : GitHub le refuse.

| Lot | Branche | Fichiers à modifier |
|---|---|---|
| A – Base médicamenteuse | `lot-a-base` | `app/donnees/base.json` |
| B – Identification | `lot-b-identification` | `app/identification.py`, `app/photo.py` |
| C – Moteur de règles | `lot-c-moteur` | `app/moteur.py` |
| D – LLM et conformité | `lot-d-llm` | `app/llm.py`, `app/conformite.py`, `app/messages.py` |
| E – Bot et profil | `lot-e-bot` | `app/bot.py`, `app/profils.py` |
| F – Intégration | `lot-f-integration` | `tests/`, `docs/`, `README.md`, `app/atlas.py`, `app/service.py`, `app/chrono.py` |

Chacun peut aussi modifier les tests de son lot, pour retirer `@a_faire` ou en ajouter.

Dans les commandes ci-dessous, remplacer `lot-c-moteur` par sa branche.

## 1. La première fois

Accepter d'abord l'invitation GitHub reçue par e-mail, puis :

```powershell
git clone https://github.com/devhyacinthe/MediSafe_AI.git
cd MediSafe_AI
git switch lot-c-moteur
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

Sous Linux ou Mac : `source .venv/bin/activate` au lieu de `.venv\Scripts\activate`.

`pytest` ne doit afficher aucun `failed`. Les `xfailed` sont les fonctions à développer.

## 2. Chaque jour, avant de commencer

```powershell
git switch lot-c-moteur
git pull
git pull --no-rebase --no-edit origin develop
.venv\Scripts\activate
pip install -r requirements.txt
```

- `git pull` récupère sa propre branche.
- `git pull … origin develop` y ajoute le travail déjà validé des autres.

Si Git refuse à cause de modifications en cours, les enregistrer d'abord (étape 3).

## 3. Enregistrer et envoyer son travail

```powershell
pytest
git status
git add app/moteur.py
git commit -m "Moteur : ajout de la duplication"
git push
```

- `git status` montre les fichiers modifiés. N'ajouter que ceux de son lot.
- Faire de petits commits, avec un message qui dit ce qui change.
- `git push` n'envoie que sur sa branche : `develop` et `main` ne changent pas.

## 4. Proposer son travail : la pull request

1. Refaire l'étape 2 pour être à jour, lancer `pytest`, puis `git push`.
2. Sur GitHub : **Pull requests > New pull request**. Choisir `base: develop`
   (**pas `main`**) et `compare: lot-c-moteur`.
3. Remplir le modèle, puis **Create pull request**.
4. Attendre les tests et la relecture. Si une correction est demandée, refaire l'étape 3 :
   la pull request se met à jour toute seule.

Ne pas attendre d'avoir tout fini : une petite pull request par fonction est plus facile à
relire. Après la fusion, continuer sur la même branche en reprenant à l'étape 2.

## 5. En cas de problème

| Problème | Solution |
|---|---|
| `CONFLICT` après un `git pull` | Ouvrir le fichier dans VS Code, choisir la bonne version, enregistrer, puis `git add <fichier>` et `git commit --no-edit` |
| Conflit trop compliqué | `git merge --abort` revient à l'état d'avant ; demander de l'aide |
| Push refusé : `fetch first` ou `non-fast-forward` | `git pull --no-rebase --no-edit`, puis `git push` |
| Push refusé sur `develop` ou `main` : `GH013` | C'est voulu. Voir la ligne suivante |
| Commit fait sur `develop` par erreur | `git switch lot-c-moteur`, puis `git merge --no-edit develop`, puis `git push` (même chose avec `main`) |
| Pull request ouverte vers `main` par erreur | Sur la page de la pull request : **Edit**, puis choisir `base: develop` |
| Annuler les modifications non enregistrées d'un fichier | `git restore <fichier>` (elles sont perdues) |
| `ModuleNotFoundError` | Activer `.venv`, puis `pip install -r requirements.txt` |

## 6. Règles

1. Ne modifier que les fichiers de son lot. Pour un autre fichier, prévenir son responsable.
2. `app/contrats.py` et `tests/donnees_test.json` ne changent qu'avec l'accord de tous.
3. Jamais de `.env`, de mot de passe ni de donnée réelle : **le dépôt est public**. En cas
   d'erreur, prévenir tout de suite : il faut changer le mot de passe, car supprimer le
   fichier ne suffit pas.
4. Ne jamais utiliser `git push --force`.

## 7. Pour le responsable de `develop` et `main`

### Pull request d'un lot vers `develop`

Avant d'accepter (**Files changed**) :

- les tests sont verts ;
- seuls les fichiers du lot sont modifiés ;
- les `@a_faire` retirés correspondent à des fonctions réellement écrites, et aucun test n'a
  été supprimé ou affaibli ;
- pour le lot A : un second membre a vérifié la source de chaque règle `VALIDEE`.

Ensuite : **Review changes > Approve**, puis **Merge pull request** (*Create a merge commit*).
Ne pas supprimer la branche : le membre continue dessus.

### Passer `develop` sur `main`

Quand `develop` est stable (fin d'étape, avant une démonstration) :

1. Essayer le bot depuis `develop` :
   ```powershell
   git switch develop
   git pull
   pytest
   python -m app.bot
   ```
   Si `MONGODB_URI` est renseigné dans `.env`, le bot lit Atlas, donc la base de `main`. Pour
   essayer celle de `develop`, mettre un `#` devant cette ligne de `.env`, puis l'enlever après.
2. Sur GitHub, ouvrir une pull request `base: main`, `compare: develop`.
3. Quand les tests sont verts, la fusionner. Ne pas supprimer `develop`.

Seule une fusion sur `main` publie `base.json` sur Atlas. Relancer ensuite le bot.
