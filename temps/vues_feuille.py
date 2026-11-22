"""
Vues de la feuille de temps du développeur (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses, droits d'accès et semaine affichée. Carte A3 : grille des heures, enregistrement et soumission.
Les règles (plus de 0 h et au plus 24 h par jour, tâche affectée et non terminée, feuille modifiable)
sont dans temps/services.py (carte Y2) : la vue construit la grille, lit le formulaire et appelle le service.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from comptes.decorateurs import role_requis
from comptes.models import Role
from projets.models import Affectation, Tache

from . import services
from .models import FeuilleTemps, SaisieTemps

RESERVE_DEVELOPPEUR = "La feuille de temps est réservée aux développeurs."

# Une feuille dans l'un de ces états peut encore être modifiée (US-43, US-44).
STATUTS_MODIFIABLES = (FeuilleTemps.Statut.BROUILLON, FeuilleTemps.Statut.REFUSEE)


@dataclass
class Case:
    """Une case de la grille : un jour d'une tâche."""

    date: date
    heures: object  # Decimal enregistré, ou le texte saisi quand l'enregistrement a échoué
    note: str
    champ_heures: str
    champ_note: str


@dataclass
class Ligne:
    """Une ligne de la grille : une tâche et ses sept cases."""

    tache: Tache
    modifiable: bool
    cases: list = field(default_factory=list)
    total: Decimal = Decimal("0")


# ---- Outils ----


def _lundi(annee, semaine):
    """Lundi de la semaine ISO demandée ; page introuvable si la semaine n'existe pas (ex. semaine 53)."""
    try:
        return date.fromisocalendar(annee, semaine, 1)
    except ValueError:
        raise Http404("Cette semaine n'existe pas.")


def _semaine_voisine(lundi, decalage_jours):
    annee, semaine, _ = (lundi + timedelta(days=decalage_jours)).isocalendar()
    return {"annee": annee, "semaine": semaine}


def _nombre(valeur):
    """Valeur d'une case pour les totaux : un nombre, ou 0 si la case est vide ou mal remplie."""
    if valeur is None or valeur == "":
        return Decimal("0")
    try:
        nombre = Decimal(str(valeur).strip().replace(",", "."))
    except InvalidOperation:
        return Decimal("0")
    return nombre if nombre.is_finite() else Decimal("0")


def _textes(erreur):
    """Les messages d'une erreur levée par un service (ValidationError ou PermissionDenied)."""
    if isinstance(erreur, ValidationError):
        return erreur.messages
    return [str(erreur)]


def _grille(employe, annee, semaine, jours, saisi=None):
    """
    Construit les données de la grille (contrat, section « Feuille de temps »).
    saisi : les valeurs envoyées par le formulaire, réaffichées telles quelles quand l'enregistrement a échoué.
    """
    feuilles = list(
        FeuilleTemps.objects.filter(employe=employe, annee=annee, semaine_numero=semaine)
        .select_related("projet", "projet__gestionnaire", "approbateur")
        .order_by("projet__code_projet")
    )
    statut_du_projet = {feuille.projet_id: feuille.statut for feuille in feuilles}

    # Heures et notes déjà enregistrées cette semaine, par (tâche, jour).
    enregistre = {}
    for saisie in SaisieTemps.objects.filter(feuille__in=feuilles):
        cle = (saisie.tache_id, saisie.date_saisie)
        heures, note = enregistre.get(cle, (Decimal("0"), ""))
        enregistre[cle] = (heures + saisie.heures_travaillees, note or saisie.commentaire)

    # Une ligne par tâche saisissable (affectée et non terminée, US-34) ou ayant déjà des heures cette semaine.
    affectees = set(
        Affectation.objects.filter(utilisateur=employe, est_active=True).values_list("tache_id", flat=True)
    )
    taches = (
        Tache.objects.filter(
            Q(pk__in=affectees) & ~Q(statut_tache=Tache.Statut.TERMINEE)
            | Q(pk__in={tache_id for tache_id, _ in enregistre})
        )
        .select_related("projet", "tache_parente")
        .order_by("projet__code_projet", "nom_tache", "pk")
    )

    lignes = []
    for tache in taches:
        # Lecture seule si la tâche est terminée, si le développeur n'y est plus affecté,
        # ou si la feuille de ce projet est soumise ou approuvée.
        modifiable = (
            tache.pk in affectees
            and tache.statut_tache != Tache.Statut.TERMINEE
            and statut_du_projet.get(tache.projet_id, FeuilleTemps.Statut.BROUILLON) in STATUTS_MODIFIABLES
        )
        ligne = Ligne(tache=tache, modifiable=modifiable)
        for jour in jours:
            heures, note = enregistre.get((tache.pk, jour), (None, ""))
            case = Case(
                date=jour,
                heures=heures,
                note=note,
                champ_heures=f"h-{tache.pk}-{jour.isoformat()}",
                champ_note=f"n-{tache.pk}-{jour.isoformat()}",
            )
            if saisi is not None and modifiable and case.champ_heures in saisi:
                case.heures = saisi[case.champ_heures].strip()
                case.note = saisi.get(case.champ_note, "").strip()
            ligne.cases.append(case)
        ligne.total = sum((_nombre(case.heures) for case in ligne.cases), Decimal("0"))
        lignes.append(ligne)

    totaux_jours = [sum((_nombre(ligne.cases[i].heures) for ligne in lignes), Decimal("0")) for i in range(7)]
    return {
        "lignes": lignes,
        "feuilles": feuilles,
        "totaux_jours": totaux_jours,
        "total_semaine": sum(totaux_jours, Decimal("0")),
        "peut_soumettre": any(feuille.statut in STATUTS_MODIFIABLES for feuille in feuilles),
    }


def _saisies_envoyees(lignes, donnees):
    """
    Les cases envoyées par le formulaire, au format de enregistrer_saisies (Y2).
    Seules les lignes modifiables sont lues : un champ ajouté à la main sur une autre ligne est ignoré.
    """
    saisies = []
    for ligne in lignes:
        if not ligne.modifiable:
            continue
        for case in ligne.cases:
            if case.champ_heures not in donnees:
                continue
            saisies.append({
                "tache": ligne.tache,
                "date": case.date,
                "heures": donnees[case.champ_heures],
                "note": donnees.get(case.champ_note, ""),
            })
    return saisies


# ---- Vues ----


@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
def feuille_temps(request):
    """/temps/feuille/ : renvoie vers la semaine en cours."""
    annee, semaine, _ = date.today().isocalendar()
    return redirect("feuille_semaine", annee=annee, semaine=semaine)


@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
def feuille_semaine(request, annee, semaine):
    """Feuille de la semaine : toutes les tâches du développeur, tous projets confondus (US-30 à 37, 43, 44)."""
    lundi = _lundi(annee, semaine)
    # jours : les 7 dates de la semaine, du lundi au dimanche, pour les colonnes de la grille.
    jours = [lundi + timedelta(days=i) for i in range(7)]
    erreurs = []
    saisi = None

    if request.method == "POST":
        lignes = _grille(request.user, annee, semaine, jours)["lignes"]
        try:
            services.enregistrer_saisies(
                employe=request.user, annee=annee, semaine=semaine, saisies=_saisies_envoyees(lignes, request.POST)
            )
        except (ValidationError, PermissionDenied) as erreur:
            # Rien n'est enregistré (le service travaille en transaction) : on réaffiche ce que le développeur a tapé.
            erreurs = _textes(erreur)
            saisi = request.POST
        else:
            messages.success(request, "Heures enregistrées.")
            # Redirection après l'envoi : actualiser la page ne renvoie pas le formulaire une deuxième fois.
            return redirect("feuille_semaine", annee=annee, semaine=semaine)

    contexte = {
        "annee": annee,
        "semaine": semaine,
        "jours": jours,
        "semaine_precedente": _semaine_voisine(lundi, -7),
        "semaine_suivante": _semaine_voisine(lundi, 7),
        "erreurs": erreurs,
        **_grille(request.user, annee, semaine, jours, saisi),
    }
    return render(request, "temps/feuille.html", contexte)


# role_requis en premier (extérieur) : un visiteur non connecté est d'abord envoyé vers la connexion,
# au lieu de recevoir une erreur 405.
@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
@require_POST
def feuille_soumettre(request, annee, semaine):
    """Soumettre la semaine (US-38, US-43) : toutes les feuilles de la semaine encore en Brouillon ou Refusée."""
    _lundi(annee, semaine)  # refuse (404) une semaine qui n'existe pas
    try:
        feuilles = services.soumettre_semaine(employe=request.user, annee=annee, semaine=semaine)
    except ValidationError as erreur:
        messages.error(request, " ".join(erreur.messages))
    else:
        projets = ", ".join(feuille.projet.code_projet for feuille in feuilles)
        messages.success(request, f"Semaine {semaine} soumise ({projets}). Votre gestionnaire va la vérifier.")
    return redirect("feuille_semaine", annee=annee, semaine=semaine)
