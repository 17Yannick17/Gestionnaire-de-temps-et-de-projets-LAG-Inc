"""
Modèles de projets (Sprint 5). Contrat : docs/sprint5/contrat_ecrans.md.

Un modèle est un Projet avec est_template=True ; il n'apparaît ni dans le tableau de bord ni dans la liste des projets.
Carte A1 : adresses, droits d'accès et liste des modèles.
Carte A3 : enregistrer comme modèle et supprimer, branchés sur les règles des modèles (projets/modeles.py, carte Y3).
Créer un projet depuis un modèle passe par l'écran Nouveau projet (projet_creer, champ « modele »).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from . import modeles as regles_modeles
from .acces import exiger, peut_gerer_modeles, peut_modifier_projet, peut_supprimer_modele
from .forms import ModeleForm
from .models import Projet
from .vues_taches import _reporter_erreurs, _texte

RESERVE_GESTIONNAIRES = "Les modèles de projets sont réservés aux gestionnaires."


def _contexte_liste(request):
    """Liste des modèles et modèle montré dans l'aperçu (?modele=<id>, sinon le premier)."""
    modeles = list(Projet.objects.filter(est_template=True).select_related("gestionnaire").order_by("code_projet", "pk"))
    choisi = next((m for m in modeles if str(m.pk) == request.GET.get("modele")), modeles[0] if modeles else None)
    return {"modeles": modeles, "modele_choisi": choisi}


def _taches(nombre):
    return f"{nombre} tâche{'s' if nombre > 1 else ''} copiée{'s' if nombre > 1 else ''}"


@login_required
def modeles_liste(request):
    """Écran 24 · Liste des modèles et aperçu de leurs tâches (US-20, US-21)."""
    exiger(peut_gerer_modeles(request.user), RESERVE_GESTIONNAIRES)
    return render(request, "projets/modeles.html", _contexte_liste(request))


@login_required
def modele_supprimer(request, modele_id):
    """Écran 24 · Supprimer un modèle après avoir retapé son code (US-24). Le créateur ou l'administrateur (D12)."""
    modele = get_object_or_404(Projet.objects.select_related("gestionnaire"), pk=modele_id, est_template=True)
    exiger(peut_supprimer_modele(request.user, modele), "Seul le gestionnaire qui a créé ce modèle peut le supprimer.")
    erreur_code = ""
    if request.method == "POST":
        code = modele.code_projet
        try:
            # Le code doit être retapé exactement ; les espaces autour sont ignorés, comme dans static/js/modeles.js.
            regles_modeles.supprimer_modele(
                acteur=request.user, modele=modele, code_confirmation=request.POST.get("code", "").strip()
            )
        except ValidationError as erreur:
            erreur_code = _texte(erreur)
        else:
            messages.success(request, f"Modèle {code} supprimé. Les projets déjà créés à partir de ce modèle ne changent pas.")
            return redirect("modeles_liste")
    contexte = {**_contexte_liste(request), "modele": modele, "erreur_code": erreur_code}
    return render(request, "projets/modele_supprimer.html", contexte)


@login_required
def projet_modele(request, projet_id):
    """Enregistrer un projet comme modèle (US-19) : le gestionnaire du projet ou l'administrateur."""
    projet = get_object_or_404(Projet, pk=projet_id, est_template=False)
    exiger(peut_modifier_projet(request.user, projet), "Seul le gestionnaire de ce projet peut l'enregistrer comme modèle.")
    contexte = {"projet": projet}
    if request.method == "POST":
        form = ModeleForm(request.POST)
        if form.is_valid():
            try:
                # Règles Y3 : copie de l'arbre des tâches et des estimations, statuts « En attente »,
                # sans affectations, heures ni dates. Le projet lui-même n'est pas modifié.
                modele = regles_modeles.enregistrer_comme_modele(acteur=request.user, projet=projet, **form.cleaned_data)
            except ValidationError as erreur:
                _reporter_erreurs(form, erreur)
            else:
                messages.success(
                    request,
                    f"Modèle {modele.code_projet} enregistré à partir de {projet.code_projet} ({_taches(modele.taches.count())}).",
                )
                # L'écran 24 s'ouvre sur l'aperçu du nouveau modèle.
                return redirect(f"{reverse('modeles_liste')}?modele={modele.pk}")
        # Contrat de Julien : form seulement après un envoi refusé (sans form, le nom proposé est le titre du projet).
        contexte["form"] = form
    return render(request, "projets/projet_modele.html", contexte)
