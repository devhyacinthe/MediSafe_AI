"""Profils des utilisateurs (lot E).

Version minimale : le profil vit en mémoire et disparaît à l'arrêt du bot.

À DÉVELOPPER (dossier, 4.3 et 5.6) : enregistrer les profils dans le fichier JSON reçu par
Profils(fichier), les modifier et les supprimer, et reconnaître les allergies.
L'identifiant Telegram n'est jamais stocké, seulement son pseudonyme.
Vérifier : pytest tests/test_profils.py tests/test_allergies.py --runxfail
"""
import hashlib
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path

FICHIER = Path(__file__).parent / "donnees" / "profils.json"


def pseudonyme(telegram_id):
    cle = os.getenv("SECRET_PSEUDONYME", "secret-de-developpement").encode()
    return hmac.new(cle, str(telegram_id).encode(), hashlib.sha256).hexdigest()[:20]


def reconnaitre_allergie(texte, base):
    """Liste des clés de la base (dci ou classe) désignées par le texte ; vide si inconnu.

    À DÉVELOPPER : accepter accents, majuscules, singulier ou pluriel, et le nom d'un
    produit. Attention : le moteur compare des clés exactes, donc « pénicillines »
    enregistré avec son accent ne déclencherait AUCUNE alerte.
    """
    raise NotImplementedError("lot E")


class Profils:
    def __init__(self, fichier=FICHIER):
        self.fichier = Path(fichier)
        self.donnees = {}

    def creer(self, pid):
        """Appelé uniquement après l'acceptation du consentement."""
        self.donnees[pid] = {"consentement_le": datetime.now(timezone.utc).isoformat(),
                             "traitements": [], "allergies": [], "conditions": {}}

    def lire(self, pid):
        """Renvoie le profil, ou None sans consentement."""
        return self.donnees.get(pid)

    def modifier(self, pid, champ, valeur):
        raise NotImplementedError("lot E")

    def supprimer(self, pid):
        raise NotImplementedError("lot E")
