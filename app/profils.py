"""Profils des utilisateurs, enregistrés dans un fichier JSON local.

L'identifiant Telegram n'est jamais stocké : on garde un pseudonyme (HMAC).
Prototype : données de test uniquement (pas de données réelles avant l'accord IPDCP).
"""
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path

FICHIER = Path(__file__).parent / "donnees" / "profils.json"


def pseudonyme(telegram_id):
    cle = os.getenv("SECRET_PSEUDONYME", "secret-de-developpement").encode()
    return hmac.new(cle, str(telegram_id).encode(), hashlib.sha256).hexdigest()[:20]


class Profils:
    def __init__(self, fichier=FICHIER):
        self.fichier = Path(fichier)
        self.donnees = json.loads(self.fichier.read_text()) if self.fichier.exists() else {}

    def _sauver(self):
        self.fichier.write_text(json.dumps(self.donnees, ensure_ascii=False, indent=1))

    def creer(self, pid):
        """Appelé uniquement après l'acceptation du consentement."""
        self.donnees[pid] = {"consentement_le": datetime.now(timezone.utc).isoformat(),
                             "traitements": [], "allergies": [], "conditions": {}}
        self._sauver()

    def lire(self, pid):
        return self.donnees.get(pid)

    def modifier(self, pid, champ, valeur):
        self.donnees[pid][champ] = valeur
        self._sauver()

    def supprimer(self, pid):
        self.donnees.pop(pid, None)
        self._sauver()
