"""
Vues des approbations du gestionnaire (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès. La liste des feuilles, l'approbation et le refus
sont branchés par la carte A3 sur les règles de temps/services.py (carte Y2).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from projets.acces import exiger

from .acces import peut_consulter_feuille, peut_traiter_feuille, peut_voir_approbations
from .models import FeuilleTemps

ECRAN_A_VENIR = "ecran_a_venir.html"
HORS_PERIMETRE = "Vous ne pouvez traiter que les feuilles des projets dont vous êtes responsable."


@login_required
def approbations(request):
    """Feuilles à vérifier et feuilles déjà traitées (US-39)."""
    exiger(peut_voir_approbations(request.user), "Les approbations sont réservées aux gestionnaires.")
    contexte = {"titre_ecran": "Approbations", "cartes": "A3 et J3"}
    return render(request, ["temps/approbations.html", ECRAN_A_VENIR], contexte)


def _feuille(feuille_id):
    # select_related : lit la feuille, l'employé, le projet et l'approbateur en une seule requête.
    return get_object_or_404(
        FeuilleTemps.objects.select_related("employe", "projet", "approbateur"), pk=feuille_id
    )


@login_required
def feuille_detail(request, feuille_id):
    """Détail d'une feuille avant décision (US-40, US-42)."""
    feuille = _feuille(feuille_id)
    exiger(peut_consulter_feuille(request.user, feuille), HORS_PERIMETRE)
    contexte = {
        "feuille": feuille,
        # Les boutons Approuver / Refuser n'apparaissent que si l'utilisateur a le droit ET que la feuille est à traiter.
        "peut_decider": (
            peut_traiter_feuille(request.user, feuille)
            and feuille.statut == FeuilleTemps.Statut.SOUMISE
        ),
        "titre_ecran": f"Feuille de {feuille.employe} · semaine {feuille.semaine_numero}",
        "cartes": "A3 et J3",
    }
    return render(request, ["temps/feuille_detail.html", ECRAN_A_VENIR], contexte)


@login_required
@require_POST
def feuille_approuver(request, feuille_id):
    """Approuver une feuille soumise (US-41, US-42, US-71)."""
    feuille = _feuille(feuille_id)
    # Droit revérifié ici : un bouton caché n'empêche pas d'envoyer la requête à la main.
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    messages.info(request, "L'approbation arrive avec la carte A3.")
    return redirect("approbations")


@login_required
@require_POST
def feuille_refuser(request, feuille_id):
    """Refuser une feuille soumise avec un motif (US-41, US-43). Champ : motif."""
    feuille = _feuille(feuille_id)
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    messages.info(request, "Le refus arrive avec la carte A3.")
    return redirect("approbations")
