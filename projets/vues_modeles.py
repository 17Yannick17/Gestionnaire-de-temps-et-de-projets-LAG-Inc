"""
Modèles de projets (Sprint 5). Contrat : docs/sprint5/contrat_ecrans.md.

Un modèle est un Projet avec est_template=True ; il n'apparaît ni dans le tableau de bord ni dans la liste des projets.
Carte A1 : adresses, droits d'accès et liste des modèles.
Carte A3 : enregistrer comme modèle et supprimer, branchés sur les règles des modèles (carte Y3).
Créer un projet depuis un modèle passe par l'écran Nouveau projet (projet_creer, champ « modele »).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .acces import exiger, peut_gerer_modeles, peut_modifier_projet, peut_supprimer_modele
from .models import Projet

RESERVE_GESTIONNAIRES = "Les modèles de projets sont réservés aux gestionnaires."


def _contexte_liste(request):
    """Liste des modèles et modèle montré dans l'aperçu (?modele=<id>, sinon le premier)."""
    modeles = list(Projet.objects.filter(est_template=True).select_related("gestionnaire").order_by("code_projet", "pk"))
    choisi = next((m for m in modeles if str(m.pk) == request.GET.get("modele")), modeles[0] if modeles else None)
    return {"modeles": modeles, "modele_choisi": choisi}


@login_required
def modeles_liste(request):
    """Écran 24 · Liste des modèles et aperçu de leurs tâches (US-20, US-21)."""
    exiger(peut_gerer_modeles(request.user), RESERVE_GESTIONNAIRES)
    return render(request, "projets/modeles.html", _contexte_liste(request))


@login_required
def modele_supprimer(request, modele_id):
    """Écran 24 · Supprimer un modèle après avoir retapé son code (US-24)."""
    modele = get_object_or_404(Projet.objects.select_related("gestionnaire"), pk=modele_id, est_template=True)
    exiger(peut_supprimer_modele(request.user, modele), "Seul le gestionnaire qui a créé ce modèle peut le supprimer.")
    if request.method == "POST":
        # Provisoire (A1) : la suppression arrive avec la carte A3.
        messages.info(request, "La suppression du modèle arrive avec la carte A3.")
        return redirect("modeles_liste")
    return render(request, "projets/modele_supprimer.html", {**_contexte_liste(request), "modele": modele})


@login_required
def projet_modele(request, projet_id):
    """Enregistrer un projet comme modèle (US-19) : le gestionnaire du projet ou l'administrateur."""
    projet = get_object_or_404(Projet, pk=projet_id, est_template=False)
    exiger(peut_modifier_projet(request.user, projet), "Seul le gestionnaire de ce projet peut l'enregistrer comme modèle.")
    if request.method == "POST":
        messages.info(request, "L'enregistrement comme modèle arrive avec la carte A3.")
        return redirect("projet_arborescence", projet_id=projet.pk)
    return render(request, "projets/projet_modele.html", {"projet": projet})
