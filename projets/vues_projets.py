"""
Modifier et supprimer un projet (Sprint 5). Contrat : docs/sprint5/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès (le gestionnaire du projet ou l'administrateur, US-65, US-66).
Carte A3 : formulaire, contenu du projet et suppression, branchés sur les règles de projets/services.py (carte Y2).
Un modèle (est_template) n'est pas un projet : ces adresses le refusent (page introuvable).
Les services revérifient les droits ; une règle qui refuse lève ValidationError, dont la vue affiche le message.
"""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from temps.models import FeuilleTemps, SaisieTemps

from . import services
from .acces import exiger, peut_modifier_projet
from .forms import ProjetModifierForm
from .models import Affectation, Projet, Tache
from .vues_taches import _nom, _reporter_erreurs, _texte

RESERVE_AU_GESTIONNAIRE = "Seul le gestionnaire de ce projet peut le modifier ou le supprimer."


def _projet(request, projet_id):
    projet = get_object_or_404(Projet.objects.select_related("gestionnaire"), pk=projet_id, est_template=False)
    exiger(peut_modifier_projet(request.user, projet), RESERVE_AU_GESTIONNAIRE)
    return projet


def _contenu(projet):
    """Les quatre lignes « Contenu du projet » des écrans 42 à 44."""
    heures = SaisieTemps.objects.filter(tache__projet=projet).aggregate(total=Sum("heures_travaillees"))["total"]
    return {
        "taches": Tache.objects.filter(projet=projet).count(),
        "heures_saisies": heures or Decimal("0"),
        # Développeurs affectés en ce moment, chacun compté une fois même s'il a plusieurs tâches.
        "developpeurs": Affectation.objects.filter(tache__projet=projet, est_active=True)
        .values("utilisateur").distinct().count(),
        "feuilles_approuvees": FeuilleTemps.objects.filter(projet=projet, statut=FeuilleTemps.Statut.APPROUVEE).count(),
    }


def _ecran(request, gabarit, projet, form, **variables):
    """Rend l'écran 42, ou les fenêtres 43 et 44 qui s'ouvrent par-dessus (même contexte)."""
    return render(request, gabarit, {"projet": projet, "form": form, "contenu": _contenu(projet), **variables})


# ---- Écran 42 · Modifier le projet ----


@login_required
def projet_modifier(request, projet_id):
    """Écran 42 · Modifier un projet et son statut (US-05, US-06, US-66). L'administrateur peut aussi le transférer (D9)."""
    projet = _projet(request, projet_id)
    if request.method == "POST":
        # Le formulaire travaille sur une copie : en cas d'erreur, l'en-tête garde les valeurs enregistrées.
        form = ProjetModifierForm(request.POST, instance=Projet.objects.get(pk=projet.pk), utilisateur=request.user)
        if form.is_valid():
            try:
                # Les champs du formulaire portent les noms des paramètres de modifier_projet (Y2).
                # « gestionnaire » n'existe que dans le formulaire de l'administrateur.
                modifie = services.modifier_projet(acteur=request.user, projet=projet, **form.cleaned_data)
            except ValidationError as erreur:
                _reporter_erreurs(form, erreur)
            else:
                message = f"Projet {modifie.code_projet} modifié."
                if modifie.gestionnaire_id != projet.gestionnaire_id:
                    message += f" Gestionnaire responsable : {_nom(modifie.gestionnaire)}."
                messages.success(request, message)
                return redirect("projet_arborescence", projet_id=projet.pk)
    else:
        form = ProjetModifierForm(instance=projet, utilisateur=request.user)
    return _ecran(request, "projets/projet_modifier.html", projet, form)


# ---- Écrans 43 et 44 · Supprimer le projet ----


def _ecran_suppression(request, projet, motif_refus):
    form = ProjetModifierForm(instance=projet, utilisateur=request.user)
    return _ecran(request, "projets/projet_supprimer.html", projet, form, motif_refus=motif_refus)


@login_required
def projet_supprimer(request, projet_id):
    """Écrans 43 et 44 · Supprimer un projet, refusé s'il a des heures ou des feuilles de temps (US-07, US-65, D10)."""
    projet = _projet(request, projet_id)
    if request.method != "POST":
        # Écran 43 si une règle interdit la suppression (motif non vide), écran 44 sinon.
        return _ecran_suppression(request, projet, services.motif_refus_suppression(projet=projet))
    code = projet.code_projet
    try:
        services.supprimer_projet(acteur=request.user, projet=projet)
    except ValidationError as erreur:
        # Des heures ont été saisies entre l'ouverture de la fenêtre et l'envoi : écran 43 avec la raison.
        return _ecran_suppression(request, projet, _texte(erreur))
    messages.success(request, f"Projet {code} supprimé, avec ses tâches et ses affectations.")
    return redirect("projets_liste")
