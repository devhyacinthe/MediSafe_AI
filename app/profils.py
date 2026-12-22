"""Profils des utilisateurs (lot E).

Un document par utilisateur, identifié par son pseudonyme (jamais l'identifiant Telegram) :
    {"consentement_le": ..., "traitements": [...], "allergies": [...], "conditions": {...}}
Ni nom, ni historique, ni photo.

Stockage :
- Profils(fichier) : fichier JSON local, au format {pseudonyme: document}. Un fichier donné
  explicitement (tests) n'utilise jamais Atlas.
- Profils() : MongoDB Atlas si MONGODB_PROFILS_URI est renseigné (choix de l'équipe pour le
  prototype, profils fictifs uniquement ; même cluster que la base, base « medisafe_profils »,
  collection « profils », _id = pseudonyme), sinon le fichier JSON local.
  Atlas est alors le SEUL stockage : s'il est
  injoignable, l'opération échoue et le bot affiche son message d'erreur. Jamais de repli
  silencieux sur le fichier, qui répartirait les profils entre deux endroits et rendrait
  /supprimer incomplet.
L'appelant charge .env avant de créer Profils() (le bot le fait au démarrage).
"""
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.identification import identifier, normaliser

FICHIER = Path(__file__).parent / "donnees" / "profils.json"
NOM_BASE, NOM_COLLECTION = "medisafe_profils", "profils"
CHAMPS = ("traitements", "allergies", "conditions")      # seuls champs modifiables


def pseudonyme(telegram_id):
    cle = os.getenv("SECRET_PSEUDONYME", "secret-de-developpement").encode()
    return hmac.new(cle, str(telegram_id).encode(), hashlib.sha256).hexdigest()[:20]


# ---- Allergies --------------------------------------------------------------------------
def _singulier(texte):
    """Forme comparable : sans accents ni casse, sans « s » final (pluriel)."""
    return " ".join(m[:-1] if len(m) > 3 and m.endswith("s") else m
                    for m in normaliser(texte).split())


def reconnaitre_allergie(texte, base):
    """Liste des clés de la base (dci ou classe) désignées par le texte ; vide si inconnu.

    Accepte accents, majuscules, singulier ou pluriel, et le nom d'un produit (on retient
    alors ses substances). Le moteur compare des clés exactes : on renvoie donc toujours la
    clé de la base (« penicillines »), jamais la saisie (« Pénicillines »).
    """
    requete = _singulier(texte)
    if not requete:
        return []
    cles = set()
    for s in base.substances.values():                  # format v2 : classe + classes
        cles |= {s["dci"], s["classe"], *s.get("classes", [])}
    for cle in sorted(cles):
        if _singulier(cle) == requete:
            return [cle]
    produits = identifier(texte, base)
    return list(produits[0]["substances"]) if produits else []


# ---- Profils ----------------------------------------------------------------------------
class Profils:
    def __init__(self, fichier=None):
        self.fichier = Path(fichier or FICHIER)
        self._uri = None if fichier else (os.getenv("MONGODB_PROFILS_URI") or None)
        self._collection = None

    # -- Atlas (ouvert à la première utilisation) --
    def _atlas(self):
        if self._uri is None:
            return None
        if self._collection is None:
            from pymongo import MongoClient
            self._collection = MongoClient(self._uri, serverSelectionTimeoutMS=5000)[NOM_BASE][NOM_COLLECTION]
        return self._collection

    # -- Fichier JSON local --
    def _lire_fichier(self):
        try:
            return json.loads(self.fichier.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _ecrire_fichier(self, donnees):
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.fichier.with_suffix(".tmp")
        temporaire.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
        temporaire.replace(self.fichier)

    # -- Interface --
    # Avec Atlas, une panne lève une exception (PyMongoError) : le bot répond « Une erreur
    # est survenue », au lieu d'écrire ailleurs ou d'annoncer une suppression non faite.
    def creer(self, pid):
        """Appelé uniquement après l'acceptation du consentement. Sans effet si le profil existe."""
        nouveau = {"consentement_le": datetime.now(timezone.utc).isoformat(),
                   "traitements": [], "allergies": [], "conditions": {}}
        if (coll := self._atlas()) is not None:
            coll.update_one({"_id": pid}, {"$setOnInsert": nouveau}, upsert=True)
            return
        donnees = self._lire_fichier()
        donnees.setdefault(pid, nouveau)
        self._ecrire_fichier(donnees)

    def lire(self, pid):
        """Renvoie le profil, ou None sans consentement."""
        if (coll := self._atlas()) is not None:
            return coll.find_one({"_id": pid}, {"_id": 0})
        return self._lire_fichier().get(pid)

    def modifier(self, pid, champ, valeur):
        """Remplace un champ du profil. Ne crée jamais de profil (pas de consentement)."""
        if champ not in CHAMPS:
            raise ValueError(f"champ non modifiable : {champ}")
        if (coll := self._atlas()) is not None:
            if not coll.update_one({"_id": pid}, {"$set": {champ: valeur}}).matched_count:
                raise KeyError(pid)
            return
        donnees = self._lire_fichier()
        if pid not in donnees:
            raise KeyError(pid)
        donnees[pid][champ] = valeur
        self._ecrire_fichier(donnees)

    def supprimer(self, pid):
        """Efface tout, immédiatement, partout. Renvoie True si un profil existait.

        Avec Atlas : supprime d'abord sur Atlas (exception si Atlas est injoignable : le
        profil n'est jamais annoncé effacé s'il ne l'est pas), puis dans le fichier local,
        au cas où une ancienne version du bot y aurait écrit.
        """
        existait = False
        if (coll := self._atlas()) is not None:
            existait = coll.delete_one({"_id": pid}).deleted_count > 0
        donnees = self._lire_fichier()
        if pid in donnees:
            del donnees[pid]
            self._ecrire_fichier(donnees)
            existait = True
        return existait
