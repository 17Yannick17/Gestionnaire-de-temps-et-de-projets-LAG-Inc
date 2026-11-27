"""
Filtres d'affichage du Kanban et de l'en-tête des vues d'un projet (maquette v3, écrans 26 et 41).

Utilisation dans un gabarit : {% load projet_vues %}
  {{ tache|affectes }}           comptes affectés (affectations actives) à la tâche
  {{ tache|heures_reelles }}     heures saisies sur la tâche elle-même
  {{ colonne.taches|totaux }}    {"reel", "estime", "pourcent"} d'une liste de tâches
  {{ projet|equipe }}            gestionnaire puis développeurs affectés à une tâche du projet
  {{ compte|initiales }}         « JZ » ; {{ compte|nom_court }} « Julien Z. »
  {{ modele|structure_modele }}  arbre d'un modèle de projet (lignes, nombre, niveaux), écrans 24 et 25

Si la vue (carte A2) annote déjà tache.heures_saisies ou précharge les affectations, ces valeurs sont reprises :
sinon, chaque filtre lit la base (une requête par tâche, sans conséquence pour la taille des projets du cours).
"""

from decimal import Decimal

from django import template
from django.db.models import Sum

register = template.Library()


@register.filter
def affectes(tache):
    # Dans l'ordre des affectations : la première personne affectée vient en premier (maquette : « Julien Z., Abdoul Z. »).
    affectations = sorted(tache.affectations.all(), key=lambda a: a.pk)
    return [a.utilisateur for a in affectations if a.est_active]


@register.filter
def heures_reelles(tache):
    valeur = getattr(tache, "heures_saisies", None)
    if valeur is None:
        valeur = tache.saisies_temps.aggregate(total=Sum("heures_travaillees"))["total"]
    return valeur or Decimal(0)


def pourcentage(reel, estime, minimum=0):
    if not estime:
        return minimum
    return max(minimum, min(100, round(reel * 100 / estime)))


@register.filter
def totaux(taches):
    reel = sum((heures_reelles(t) for t in taches), Decimal(0))
    estime = sum((t.heures_estimees or Decimal(0) for t in taches), Decimal(0))
    return {"reel": reel, "estime": estime, "pourcent": pourcentage(reel, estime)}


ORDRE_MAQUETTE = ["ACTIVE", "EN_ATTENTE", "EN_REVISION", "TERMINEE"]


def codes_wbs(projet):
    """
    Numéro WBS de chaque tâche du projet (« 2.1.2 »), calculé depuis l'arborescence :
    les tâches sœurs sont numérotées dans l'ordre de création. Aucun champ en base n'est nécessaire.
    """
    from projets.models import Tache

    enfants = {}
    for pk, parent in Tache.objects.filter(projet=projet).order_by("pk").values_list("pk", "tache_parente_id"):
        enfants.setdefault(parent, []).append(pk)
    codes = {}

    def numeroter(parent, prefixe):
        for rang, pk in enumerate(enfants.get(parent, []), start=1):
            codes[pk] = f"{prefixe}{rang}"
            numeroter(pk, f"{codes[pk]}.")

    numeroter(None, "")
    return codes


@register.filter
def ordre_statuts(statuts):
    """Statuts (code, libellé) dans l'ordre de la maquette 28 : En attente, Active, En révision, Terminée."""
    if not statuts:
        from projets.models import Tache

        statuts = Tache.Statut.choices
    rang = {"EN_ATTENTE": 0, "ACTIVE": 1, "EN_REVISION": 2, "TERMINEE": 3}
    return sorted(statuts, key=lambda statut: rang.get(statut[0], 4))


@register.filter
def code_wbs(tache):
    """Numéro WBS d'une tâche (« 2.1.2 »), pour les listes hors arborescence (maquette 29, Mes tâches)."""
    projet = tache.projet
    codes = getattr(projet, "_codes_wbs", None)
    if codes is None:
        codes = codes_wbs(projet)
        projet._codes_wbs = codes  # gardé sur l'objet projet : un seul calcul par projet et par page
    return codes.get(tache.pk, "")


@register.filter
def kanban_maquette(colonnes):
    """
    Colonnes du Kanban comme la maquette 41 :
    - dans l'ordre Active, En attente, En révision, Terminée ;
    - seulement les tâches de dernier niveau (sans sous-tâche), triées par numéro WBS ;
    - chaque tâche reçoit code_wbs (« 2.2 ») et lot (« Lot 2 »).
    """
    colonnes = list(colonnes)
    toutes = [t for colonne in colonnes for t in colonne.taches]
    if not toutes:
        return sorted(colonnes, key=lambda c: _rang(c.code))
    parents = {t.tache_parente_id for t in toutes if t.tache_parente_id}
    from projets.models import Tache

    parents |= set(Tache.objects.filter(tache_parente__in=toutes).values_list("tache_parente_id", flat=True))
    codes = codes_wbs(toutes[0].projet)

    def cle(tache):
        return [int(n) for n in tache.code_wbs.split(".") if n.isdigit()]

    resultat = []
    for colonne in sorted(colonnes, key=lambda c: _rang(c.code)):
        feuilles = []
        for tache in colonne.taches:
            if tache.pk in parents:
                continue
            tache.code_wbs = codes.get(tache.pk, "")
            tache.lot = f"Lot {tache.code_wbs.split('.')[0]}" if tache.code_wbs else ""
            feuilles.append(tache)
        resultat.append(type("Colonne", (), {"code": colonne.code, "libelle": colonne.libelle,
                                             "taches": sorted(feuilles, key=cle)}))
    return resultat


@register.filter
def structure_modele(projet):
    """
    Structure de tâches d'un modèle de projet (maquette v3, écrans 24 et 25, carte J3 du Sprint 5), dans l'ordre WBS :
    {"lignes": [{"code", "nom", "niveau", "libelle"}], "nombre": nombre de tâches, "niveaux": profondeur}.
    Libellé comme la maquette : « 1 · Analyse » pour un lot de premier niveau, « 1.1 Ateliers client » ensuite.
    """
    from projets.models import Tache

    codes = codes_wbs(projet)
    noms = dict(Tache.objects.filter(projet=projet).values_list("pk", "nom_tache"))
    lignes = []
    for pk, code in sorted(codes.items(), key=lambda paire: [int(n) for n in paire[1].split(".")]):
        niveau = code.count(".")
        separateur = " · " if niveau == 0 else " "
        lignes.append({"code": code, "nom": noms.get(pk, ""), "niveau": niveau, "libelle": f"{code}{separateur}{noms.get(pk, '')}"})
    return {
        "lignes": lignes,
        "nombre": len(lignes),
        "niveaux": max((ligne["niveau"] for ligne in lignes), default=-1) + 1,
    }


@register.filter
def numeroter(arbre, projet):
    """
    Arborescence comme la maquette 26 : chaque nœud reçoit code_wbs (« 2.1.2 »), estime_total (son estimé, ou pour
    une tâche parente la somme de ses sous-tâches) et depasse (réel supérieur à l'estimé) ; les nœuds sont triés
    par numéro WBS, comme sur le Kanban.
    """
    codes = codes_wbs(projet)

    def cle(noeud):
        return [int(n) for n in codes.get(noeud.tache.pk, "0").split(".")]

    def parcourir(noeuds):
        noeuds = sorted(noeuds, key=cle)
        for noeud in noeuds:
            noeud.code_wbs = codes.get(noeud.tache.pk, "")
            noeud.enfants = parcourir(noeud.enfants)
            if noeud.enfants:
                noeud.estime_total = sum((e.estime_total for e in noeud.enfants), Decimal(0))
            else:
                noeud.estime_total = noeud.heures_estimees or Decimal(0)
            noeud.depasse = (noeud.heures_saisies or 0) > noeud.estime_total
        return noeuds

    return parcourir(list(arbre))


def _rang(code):
    return ORDRE_MAQUETTE.index(code) if code in ORDRE_MAQUETTE else len(ORDRE_MAQUETTE)


@register.filter
def toutes_taches(colonnes):
    """Toutes les tâches des colonnes du Kanban, pour le résumé du tableau."""
    return [t for colonne in colonnes for t in colonne.taches]


@register.filter
def avancement(tache):
    """Largeur de la barre d'une carte : au moins 2 % pour rester visible, au plus 100 %."""
    return pourcentage(heures_reelles(tache), tache.heures_estimees, minimum=2)


@register.filter
def depassement(tache):
    """Heures au-delà de l'estimation, ou 0."""
    ecart = heures_reelles(tache) - (tache.heures_estimees or Decimal(0))
    return ecart if ecart > 0 else Decimal(0)


@register.filter
def equipe(projet):
    membres = [projet.gestionnaire] if projet.gestionnaire_id else []
    from comptes.models import Utilisateur

    # Développeurs dans l'ordre de leur première affectation au projet (maquette : MB, JZ, AZ).
    from django.db.models import Min

    developpeurs = (Utilisateur.objects.filter(affectations__tache__projet=projet, affectations__est_active=True)
                    .exclude(pk=projet.gestionnaire_id).annotate(premiere=Min("affectations__pk")).order_by("premiere"))
    return membres + list(developpeurs)


@register.filter
def initiales(compte):
    return f"{compte.first_name[:1]}{compte.last_name[:1]}".upper() or compte.email[:1].upper()


@register.filter
def nom_court(compte):
    if compte.last_name:
        return f"{compte.first_name} {compte.last_name[:1]}."
    return compte.first_name or compte.email
