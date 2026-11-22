"""
Vues des approbations du gestionnaire (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès. Carte A3 : listes des feuilles, détail, approbation et refus,
branchés sur les règles de temps/services.py (carte Y2). Les services revérifient les droits.
"""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from projets.acces import est_admin, exiger

from . import services
from .acces import peut_consulter_feuille, peut_traiter_feuille, peut_voir_approbations
from .models import FeuilleTemps

HORS_PERIMETRE = "Vous ne pouvez traiter que les feuilles des projets dont vous êtes responsable."


def _feuille(feuille_id):
    # select_related : lit la feuille, l'employé, le projet et l'approbateur en une seule requête.
    return get_object_or_404(
        FeuilleTemps.objects.select_related("employe", "projet", "projet__gestionnaire", "approbateur"), pk=feuille_id
    )


def _description(feuille):
    return f"{feuille.employe} ({feuille.projet.code_projet}, semaine {feuille.semaine_numero})"


@login_required
def approbations(request):
    """Feuilles à vérifier et feuilles déjà traitées (US-39)."""
    exiger(peut_voir_approbations(request.user), "Les approbations sont réservées aux gestionnaires.")

    feuilles = (
        FeuilleTemps.objects.select_related("employe", "projet", "approbateur")
        # Total de chaque feuille calculé par la base, en une seule requête pour toute la liste.
        .annotate(
            total_heures=Coalesce(Sum("saisies__heures_travaillees"), Value(Decimal("0")), output_field=DecimalField())
        )
    )
    # Périmètre : les projets du gestionnaire connecté ; l'admin voit tout (énoncé 2.2, US-71).
    if not est_admin(request.user):
        feuilles = feuilles.filter(projet__gestionnaire=request.user)

    contexte = {
        "a_traiter": list(feuilles.filter(statut=FeuilleTemps.Statut.SOUMISE).order_by("date_soumission", "pk")),
        "traitees": list(
            feuilles.filter(statut__in=[FeuilleTemps.Statut.APPROUVEE, FeuilleTemps.Statut.REFUSEE])
            .order_by("-date_decision", "-pk")
        ),
    }
    return render(request, "temps/approbations.html", contexte)


@login_required
def feuille_detail(request, feuille_id):
    """Détail d'une feuille avant décision (US-40, US-42)."""
    feuille = _feuille(feuille_id)
    exiger(peut_consulter_feuille(request.user, feuille), HORS_PERIMETRE)

    saisies = list(
        feuille.saisies.select_related("tache", "tache__tache_parente").order_by("date_saisie", "tache__nom_tache", "pk")
    )
    contexte = {
        "feuille": feuille,
        # Les boutons Approuver / Refuser n'apparaissent que si l'utilisateur a le droit ET que la feuille est à traiter.
        "peut_decider": (
            peut_traiter_feuille(request.user, feuille)
            and feuille.statut == FeuilleTemps.Statut.SOUMISE
        ),
        "saisies": saisies,
        "total_heures": sum((s.heures_travaillees for s in saisies), Decimal("0")),
    }
    return render(request, "temps/feuille_detail.html", contexte)


@login_required
@require_POST
def feuille_approuver(request, feuille_id):
    """Approuver une feuille soumise (US-41, US-42, US-71). La feuille devient définitive (US-44)."""
    feuille = _feuille(feuille_id)
    # Droit revérifié ici : un bouton caché n'empêche pas d'envoyer la requête à la main.
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    try:
        services.approuver(acteur=request.user, feuille=feuille)
    except ValidationError as erreur:
        # Par exemple une feuille déjà traitée depuis une autre fenêtre : on revient sur son détail.
        messages.error(request, " ".join(erreur.messages))
        return redirect("feuille_detail", feuille_id=feuille.pk)
    messages.success(request, f"Feuille de {_description(feuille)} approuvée.")
    return redirect("approbations")


@login_required
@require_POST
def feuille_refuser(request, feuille_id):
    """Refuser une feuille soumise avec un motif (US-41, US-43). Champ : motif. La feuille redevient modifiable."""
    feuille = _feuille(feuille_id)
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    try:
        services.refuser(acteur=request.user, feuille=feuille, motif=request.POST.get("motif", ""))
    except ValidationError as erreur:
        # Motif vide ou feuille déjà traitée : on revient sur le détail, au formulaire de refus.
        messages.error(request, " ".join(erreur.messages))
        return redirect(reverse("feuille_detail", args=[feuille.pk]) + "#refus")
    messages.success(request, f"Feuille de {_description(feuille)} refusée. Le développeur verra votre motif.")
    return redirect("approbations")
