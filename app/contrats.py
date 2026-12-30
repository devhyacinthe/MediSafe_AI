"""Contrats partagés entre les lots : formats d'échange et constantes.

Ce fichier est la référence commune. On ne le modifie qu'après accord de toute l'équipe,
car chaque lot code et teste contre ces formats (voir le dossier de conception, chap. 4).

  Lot A (base)        produit  Base       à partir de app/donnees/base.json
  Lot B (identif.)    lit      Base       et renvoie une liste de Produit
  Lot C (moteur)      lit      Profil, Produit, Base   et renvoie un Rapport
  Lot D (explication) lit      Rapport    et renvoie un texte
  Lot E (bot)         produit  Profil     et affiche le texte
"""
from typing import Literal, TypedDict

# ---- Échelles et codes ---------------------------------------------------------------
GRAVITES_REGLE = ["CONTRE_INDICATION", "DECONSEILLEE", "PRECAUTION", "A_PRENDRE_EN_COMPTE"]
# Niveaux possibles dans un rapport, du plus grave au moins grave.
ORDRE = GRAVITES_REGLE + ["INFORMATION_INSUFFISANTE", "AUCUNE_DOCUMENTEE"]
TYPES_SUBSTANCE = ["MEDICAMENT", "COMPLEMENT", "PLANTE"]
TYPES_REGLE = ["INTERACTION", "CONTRE_INDICATION"]
CONDITIONS = ["GROSSESSE", "ALLAITEMENT", "INSUFFISANCE_RENALE", "MOINS_DE_15_ANS"]
STATUTS = ["VALIDEE", "BROUILLON"]                 # le moteur n'utilise que VALIDEE
TYPES_ALERTE = ["INTERACTION", "CONTRE_INDICATION", "ALLERGIE", "DUPLICATION",
                "NON_DOCUMENTEE"]
PREFIXE_CLASSE = "classe:"                         # "classe:ains" vise toute la classe
FRAICHEUR_JOURS = 30

Gravite = Literal["CONTRE_INDICATION", "DECONSEILLEE", "PRECAUTION", "A_PRENDRE_EN_COMPTE",
                  "INFORMATION_INSUFFISANTE", "AUCUNE_DOCUMENTEE"]


# ---- Base médicamenteuse (fichier JSON, lot A) ------------------------------------------
class Substance(TypedDict):
    dci: str                  # clé : minuscules, sans accents (ex. "acide acetylsalicylique")
    nom: str
    classe: str               # classe principale (allergies, affichage) ; figure dans classes
    classes: list[str]        # toutes les classes du Thésaurus qui contiennent la substance
    type: str                 # MEDICAMENT | COMPLEMENT | PLANTE
    documentee: bool          # False -> refus motivé (gris)


class Produit(TypedDict, total=False):
    id: str                   # "P001" ; obligatoire
    nom: str                  # obligatoire
    substances: list[str]     # dci ; au moins une ; obligatoire
    synonymes: list[str]      # noms commerciaux, orthographes ; obligatoire (peut être vide)
    dosage: str
    forme: str


class Regle(TypedDict, total=False):
    id: str                   # "R001"
    type: str                 # INTERACTION | CONTRE_INDICATION
    elements: list[str]       # INTERACTION : exactement 2 éléments (dci ou "classe:x")
    element: str              # CONTRE_INDICATION : 1 élément
    condition: str            # CONTRE_INDICATION : une des CONDITIONS
    gravite: str              # une des GRAVITES_REGLE ; avec niveaux : la plus grave
    niveaux: list[dict]       # facultatif : [{"gravite", "si"}] quand le niveau dépend de la
                              # dose, d'un antécédent ou de l'indication (au moins 2)
    page: int                 # facultatif : page du Thésaurus, pour la relecture
    explication: str
    conduite: str
    source: str               # clé de la section "sources"
    statut: str               # VALIDEE | BROUILLON


# ---- Profil (lot E -> lot C) -------------------------------------------------------------
class Profil(TypedDict):
    traitements: list[str]                    # identifiants de produits suivis
    allergies: list[str]                      # dci ou classes
    conditions: dict[str, bool | None]     # clé absente ou None = non renseignée


# ---- Rapport du moteur (lot C -> lots D et E) -----------------------------------------
class ProduitRapport(TypedDict):
    id: str
    nom: str


class Alerte(TypedDict):
    regle: str | None      # id de la règle appliquée, None pour allergie/duplication/gris
    type: str                 # un des TYPES_ALERTE
    gravite: str              # un des ORDRE sauf AUCUNE_DOCUMENTEE
    titre: str
    explication: str
    conduite: str
    source: str | None     # libellé de la source, None si la règle vient du profil


class Rapport(TypedDict):
    produit: ProduitRapport   # plusieurs produits : ids joints par « + », noms par « + »
    produits: list[ProduitRapport]   # le ou les produits vérifiés
    niveau: str               # gravité la plus haute, ou AUCUNE_DOCUMENTEE si aucune alerte
    alertes: list[Alerte]     # triées de la plus grave à la moins grave
    questions: list[str]      # informations manquantes à demander à l'utilisateur
    version_base: str
    base_a_jour: bool         # False si la base a plus de FRAICHEUR_JOURS jours
