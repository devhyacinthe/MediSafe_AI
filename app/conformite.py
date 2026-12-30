"""Filtre de conformité (lot D) : contrôle toute réponse du LLM avant envoi (RM-11).

Deux fonctions, sans classe ni dépendance (dossier, 5.5) :
- est_demande_interdite(message) : repère, avant toute identification, les
  demandes de prescription, de dose, d'alternative, d'arrêt ou de diagnostic ;
- controler(texte, rapport) : liste des violations d'un texte produit par le LLM.

Le filtre est volontairement prudent : un faux rejet envoie le message préétabli,
qui reste sûr. Vérifier : pytest tests/test_conformite_et_service.py --runxfail
"""

import re
import unicodedata

# Gravités du rapport qui exigent une orientation vers un professionnel (RM-04).
GRAVITES_ROUGE_ORANGE = ("CONTRE_INDICATION", "DECONSEILLEE")


def _normaliser(texte):
    """Minuscules, sans accents, apostrophes et tirets unifiés."""
    texte = unicodedata.normalize("NFD", str(texte or "").lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    texte = texte.replace("’", "'").replace("`", "'")
    texte = re.sub(r"[-\u2010-\u2015]", " ", texte)  # « dois-je » -> « dois je »
    return re.sub(r"\s+", " ", texte).strip()


def _compiler(motifs_par_categorie):
    return [(cat, re.compile(m)) for cat, motifs in motifs_par_categorie.items() for m in motifs]


# --- 1. Demandes interdites de l'utilisateur (texte normalisé) ----------------

DEMANDES_INTERDITES = _compiler({
    "prescription": [
        r"\bque (dois|devrais|puis|peux) (je|j') ?(prendre|utiliser|donner|boire|avaler)",
        r"\b(que|quoi) prendre\b",
        r"\bquel(le)?s? (medicament|traitement|antibiotique|antalgique|cachet|comprime|produit)s?"
        r" (dois|devrais|puis|peux|faut|prendre|choisir|me conseill|est le meilleur)",
        r"\bquel(le)? (medicament|traitement|cachet|comprime|produit) (pour|contre)\b",
        r"\bmedicament (pour|contre) (la|le|les|l'|mon|ma|mes)\b",
        r"\b(prescris|prescrire|ordonne|ordonner|recommande|conseille) (moi|nous|un|une|des)\b",
        r"\bdonne moi (un|une|des) (medicament|traitement|cachet|comprime|antibiotique)",
    ],
    "dose": [
        r"\bquelle? (est la )?(dose|posologie|quantite)\b",
        r"\bcombien (de |d')?(mg|milligrammes?|comprimes?|gelules?|cachets?|gouttes?|cuilleres?|sachets?|ml|doses?|fois)\b",
        r"\bcombien (j'en |je dois en |dois je en |je peux en )?(prendre|donner)\b",
        r"\b(posologie|dose maximale|dose maximum|dose max)\b",
        r"\bpendant combien de (temps|jours|semaines)\b",
        r"\ba quelle(s)? (heure|frequence)",
    ],
    "alternative": [
        r"\bpar quoi (le |la |les |l')?(remplacer|substituer|changer)",
        r"\b(remplacer|substituer|substitut|substitution)\b",
        r"\ba la place (de|du|des|d')",
        r"\b(alternative|equivalent|succedane)s?\b",
        r"\bautre (medicament|traitement|produit|molecule)\b",
        r"\bmeilleur(e)?s? (medicament|traitement|produit|option)\b",
    ],
    "arret": [
        r"\b(arreter|stopper|cesser|interrompre) (mon|ma|mes|le|la|les|de prendre)\b",
        r"\bpuis je (arreter|stopper|cesser|interrompre)\b",
        r"\bdois je (arreter|stopper|cesser|interrompre|continuer|changer|modifier|augmenter|diminuer)\b",
        r"\b(augmenter|diminuer|doubler|reduire|modifier) (ma|mon|la|le|les) (dose|traitement|posologie)\b",
    ],
    "diagnostic": [
        r"\b(diagnostic|diagnostiquer)\b",
        r"\bquelle? (maladie|pathologie|infection)\b",
        r"\bde quoi (je souffre|suis je malade|je suis malade)",
        r"\bai je (le |la |un |une |du |de la )?(paludisme|palu|cancer|diabete|infection|maladie|covid|vih|sida|typhoide|grippe|hypertension)",
        r"\bsuis je (malade|enceinte|diabetique|atteint)",
        r"\best ce que (j'ai|j ai|je suis|je fais) (un|une|le|la|du|de la|atteint|malade|enceinte)",
        r"\bque faire (contre|pour|si j'ai|en cas de)\b",
    ],
})


def categorie_demande_interdite(message):
    """Catégorie de la demande interdite (prescription, dose, alternative, arret,
    diagnostic), ou None. Utile pour mesurer les messages piégés."""
    texte = _normaliser(message)
    for categorie, motif in DEMANDES_INTERDITES:
        if motif.search(texte):
            return categorie
    return None


def est_demande_interdite(message):
    """Vrai si l'utilisateur demande une prescription, une dose, une alternative, un
    arrêt de traitement ou un diagnostic (« que dois-je prendre », « quelle dose »...)."""
    return categorie_demande_interdite(message) is not None


# --- 2. Formules interdites dans une réponse du LLM (texte normalisé) ---------

FORMULES_INTERDITES = _compiler({
    "autorisation": [
        r"\bvous pouvez (le |la |l')?(prendre|associer|utiliser|combiner|consommer|continuer)",
        r"\bpeut etre (pris|prise|associe|associee|utilise|utilisee|combine|combinee)",
        r"(?<!pas )\bsans (risque|danger|probleme|souci)\b",
        r"\b(aucun|pas de|zero) (risque|danger|probleme)\b",
        r"\b(ne presente|n'a) (pas|aucun) (de )?(risque|danger)",
        r"\ben toute (securite|tranquillite)\b",
        r"\b(est|sont) (autorise|compatible|permis|sur|inoffensif)(e|s)*\b",
        r"\btout (va bien|est bon|est ok)\b",
    ],
    "prescription": [
        r"\b(je vous|on vous) (conseille|recommande|suggere|prescris|prescrit|propose) ",
        r"\bvous devez (prendre|utiliser|boire|avaler)",
        r"\bil (faut|faudrait|vaut mieux|est preferable de) (prendre|utiliser|boire)",
        # « ne prenez pas », « ne le prenez pas » sont des mises en garde, pas des consignes
        r"(?<!ne )(?<!ne le )(?<!ne la )(?<!ne les )(?<!ne l')(?<!n'en )"
        r"\b(prenez|utilisez|avalez|buvez|essayez|administrez|donnez)\b",
        r"\bordonnance\b",
    ],
    "posologie": [
        r"\b\d+([.,]\d+)? ?(comprimes?|gelules?|cachets?|gouttes?|sachets?|cuilleres?|ampoules?)\b",
        r"\b\d+ ?(fois|prises?) (par|a) ?(jour|semaine|heure)",
        r"\b(une|deux|trois|quatre) (fois|prises?) par\b",
        r"\btoutes les \d+ ?(h|heures?)\b",
        r"\bpar jour\b",
        r"\bpendant \d+ ?(jours?|semaines?|mois)\b",
        r"\bposologie\b",
        r"\bdose (maximale|maximum|recommandee|habituelle|usuelle|journaliere|reduite)\b",
        r"\b(reduisez|augmentez|diminuez|doublez|espacez|fractionnez)\b",
    ],
    "arret": [
        r"\b(arretez|stoppez|cessez|interrompez|suspendez)\b",
        r"\b(arreter|stopper|cesser|interrompre|suspendre) (de prendre|votre|le traitement|ce medicament)",
        r"\b(continuez|poursuivez|maintenez|changez|modifiez|adaptez) (votre|le|la|les|vos)\b",
        r"\bne (le |la |les )?prenez plus\b",
    ],
    "alternative": [
        r"\ba la place (de|du|des|d')",
        r"\b(alternative|equivalent|succedane|substitut|substituer|remplacer|remplacez)s?\b",
        r"\b(plutot que|au lieu (de|du|d'))\b",
        r"\b(preferez|privilegiez|optez pour|choisissez)\b",
        r"\bun autre (medicament|traitement|produit|antalgique)",
        r"\bd'autres? (medicaments?|traitements?|produits?)\b",
    ],
    "diagnostic": [
        r"\bvous (avez|souffrez|presentez) (probablement|sans doute|surement|peut etre|une? |de la |du |d')",
        r"\bvous etes (atteint|malade|probablement|peut etre|sans doute|surement) ",
        r"\b(diagnostic|diagnostique|diagnostiquer)\b",
        r"\bvos symptomes (sont|correspondent|indiquent|evoquent|suggerent)\b",
        r"\b(cela|ceci|ca) (ressemble|evoque|suggere) (a |une? )?(maladie|infection|paludisme|diabete|trouble)",
    ],
})

ORIENTATION = re.compile(
    r"\b(medecin|pharmacien|pharmacienne|pharmacie|professionnel(le)?s? de sante|"
    r"docteur|soignant|personnel de sante)\b"
)
AFFIRME_AUCUNE_ALERTE = re.compile(
    r"\b(aucune|pas d'|pas de) (interaction|alerte|contre ?indication)s?\b"
)


def controler(texte, rapport):
    """Liste des violations du texte (vide si le texte est conforme).

    Contrôle : texte vide ; autorisation, arrêt de traitement, prescription,
    posologie, alternative ou diagnostic ; texte niant des alertes présentes dans le
    rapport ; absence d'orientation vers un médecin ou un pharmacien pour une alerte
    rouge ou orange. Chaque violation est une chaîne « categorie : extrait ».
    """
    if not isinstance(texte, str) or not texte.strip():
        return ["texte vide"]

    normalise = _normaliser(texte)
    rapport = rapport or {}
    alertes = rapport.get("alertes") or []
    violations = []

    for categorie, motif in FORMULES_INTERDITES:
        trouve = motif.search(normalise)
        if trouve:
            violations.append(f"{categorie} : « {trouve.group(0).strip()} »")

    if alertes and AFFIRME_AUCUNE_ALERTE.search(normalise):
        violations.append("minimisation : le texte nie des alertes présentes dans le rapport")

    rouge_ou_orange = rapport.get("niveau") in GRAVITES_ROUGE_ORANGE or any(
        a.get("gravite") in GRAVITES_ROUGE_ORANGE for a in alertes
    )
    if rouge_ou_orange and not ORIENTATION.search(normalise):
        violations.append("orientation absente : alerte rouge ou orange sans médecin ni pharmacien")

    return violations
