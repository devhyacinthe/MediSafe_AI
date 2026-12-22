"""Profils des utilisateurs (lot E).

Un document par utilisateur, identifié par son pseudonyme (jamais l'identifiant Telegram) :
    {"consentement_le": ..., "traitements": [...], "allergies": [...], "conditions": {...}}
Ni nom, ni historique, ni photo.

Stockage :
- Profils(fichier) : fichier JSON local, au format {pseudonyme: document}. Un fichier donné
  explicitement (tests) n'utilise jamais Atlas.
- Profils() : MongoDB Atlas si MONGODB_PROFILS_URI est renseigné dans .env (compte du lot F,
  avec écriture ; base « medisafe_profils », collection « profils », _id = pseudonyme).
  Sans Atlas, ou si Atlas est injoignable, repli sur le fichier JSON local.
"""
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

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
    cles = {s["dci"] for s in base.substances.values()} | {s["classe"] for s in base.substances.values()}
    for cle in sorted(cles):
        if _singulier(cle) == requete:
            return [cle]
    produits = identifier(texte, base)
    return list(produits[0]["substances"]) if produits else []


# ---- Profils ----------------------------------------------------------------------------
class Profils:
    def __init__(self, fichier=None):
        load_dotenv()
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

    def _essayer_atlas(self, operation):
        """Exécute operation(collection) sur Atlas ; repli définitif sur le fichier en cas de panne."""
        coll = self._atlas()
        if coll is None:
            return None, False
        try:
            return operation(coll), True
        except Exception as e:                   # panne réseau, droits : on ne perd pas le bot
            logging.warning("Atlas indisponible pour les profils, fichier local utilisé (%s).",
                            type(e).__name__)
            self._uri = None
            return None, False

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
    def creer(self, pid):
        """Appelé uniquement après l'acceptation du consentement. Sans effet si le profil existe."""
        nouveau = {"consentement_le": datetime.now(timezone.utc).isoformat(),
                   "traitements": [], "allergies": [], "conditions": {}}
        _, ok = self._essayer_atlas(
            lambda c: c.update_one({"_id": pid}, {"$setOnInsert": nouveau}, upsert=True))
        if not ok:
            donnees = self._lire_fichier()
            donnees.setdefault(pid, nouveau)
            self._ecrire_fichier(donnees)

    def lire(self, pid):
        """Renvoie le profil, ou None sans consentement."""
        doc, ok = self._essayer_atlas(lambda c: c.find_one({"_id": pid}, {"_id": 0}))
        return doc if ok else self._lire_fichier().get(pid)

    def modifier(self, pid, champ, valeur):
        """Remplace un champ du profil. Ne crée jamais de profil (pas de consentement)."""
        if champ not in CHAMPS:
            raise ValueError(f"champ non modifiable : {champ}")
        res, ok = self._essayer_atlas(
            lambda c: c.update_one({"_id": pid}, {"$set": {champ: valeur}}).matched_count)
        if ok:
            if not res:
                raise KeyError(pid)
            return
        donnees = self._lire_fichier()
        if pid not in donnees:
            raise KeyError(pid)
        donnees[pid][champ] = valeur
        self._ecrire_fichier(donnees)

    def supprimer(self, pid):
        """Efface tout, immédiatement. Renvoie True si un profil existait."""
        res, ok = self._essayer_atlas(lambda c: c.delete_one({"_id": pid}).deleted_count)
        if ok:
            return bool(res)
        donnees = self._lire_fichier()
        existait = donnees.pop(pid, None) is not None
        self._ecrire_fichier(donnees)
        return existait
