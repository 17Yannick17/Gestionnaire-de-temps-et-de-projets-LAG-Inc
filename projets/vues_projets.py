"""
Modifier et supprimer un projet (Sprint 5). Contrat : docs/sprint5/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès (le gestionnaire du projet ou l'administrateur, US-65, US-66).
Carte A3 : formulaire, contenu du projet et règles de suppression, branchés sur projets/services.py (carte Y2).
Un modèle (est_template) n'est pas un projet : ces adresses le refusent (page introuvable).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .acces import exiger, peut_modifier_projet
from .models import Projet

RESERVE_AU_GESTIONNAIRE = "Seul le gestionnaire de ce projet peut le modifier ou le supprimer."


def _projet(request, projet_id):
    projet = get_object_or_404(Projet.objects.select_related("gestionnaire"), pk=projet_id, est_template=False)
    exiger(peut_modifier_projet(request.user, projet), RESERVE_AU_GESTIONNAIRE)
    return projet


@login_required
def projet_modifier(request, projet_id):
    """Écran 42 · Modifier un projet et son statut (US-05, US-06, US-66)."""
    projet = _projet(request, projet_id)
    if request.method == "POST":
        # Provisoire (A1) : l'enregistrement arrive avec la carte A3.
        messages.info(request, "La modification du projet arrive avec la carte A3.")
        return redirect("projet_arborescence", projet_id=projet.pk)
    return render(request, "projets/projet_modifier.html", {"projet": projet})


@login_required
def projet_supprimer(request, projet_id):
    """Écrans 43 et 44 · Supprimer un projet, refusé s'il a des heures (US-07, US-65)."""
    projet = _projet(request, projet_id)
    if request.method == "POST":
        messages.info(request, "La suppression du projet arrive avec la carte A3.")
        return redirect("projet_modifier", projet_id=projet.pk)
    return render(request, "projets/projet_supprimer.html", {"projet": projet, "motif_refus": ""})
