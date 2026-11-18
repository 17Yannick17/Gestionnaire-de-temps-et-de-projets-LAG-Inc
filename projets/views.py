from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Prefetch
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from comptes.decorateurs import role_requis
from comptes.models import Role

from .forms import ProjetForm
from .models import Affectation, Projet, Tache


@login_required
def taches_liste(request):
    if request.user.role.code_role != Role.Code.DEVELOPPEUR:
        raise PermissionDenied

    taches = (
        Tache.objects
        .filter(
            affectations__utilisateur=request.user,
            affectations__est_active=True,
        )
        .select_related("projet", "tache_parente")
        .prefetch_related(
            Prefetch(
                "affectations",
                queryset=Affectation.objects.filter(
                    est_active=True
                ).select_related("utilisateur"),
                to_attr="affectations_actives"
            )
        )
        # Maquette v3, écran 29 : la tâche à l'échéance la plus proche en premier, les tâches sans échéance à la fin.
        .order_by(F("date_echeance").asc(nulls_last=True), "projet__code_projet", "nom_tache")
    )

    return render(
        request,
        "projets/taches_liste.html",
        {"taches": taches}
    )


@role_requis(Role.Code.GESTIONNAIRE, message="Le tableau de bord est réservé aux gestionnaires de projet.")
def tableau_de_bord(request):
    """
    Espace du gestionnaire (carte A1).
    Variable « projets » : les projets du gestionnaire connecté, sans les modèles, triés par échéance (les projets sans échéance à la fin), puis par code.
    Gabarit : projets/tableau_de_bord.html (écran : carte J2).
    """
    projets = (
        Projet.objects
        .filter(gestionnaire=request.user, est_template=False)
        .order_by(F("date_echeance").asc(nulls_last=True), "code_projet")
    )
    return render(
        request,
        "projets/tableau_de_bord.html",
        {"projets": projets}
    )


@role_requis(Role.Code.GESTIONNAIRE, message="Seul un gestionnaire peut créer un projet.")
def projet_creer(request):
    """
    Création d'un projet par le gestionnaire connecté (cartes A1 et A2).
    Variable « form » : le formulaire ProjetForm (champs : contrat C0, section 5).
    Le gestionnaire du projet est toujours l'utilisateur connecté, jamais une valeur envoyée par le formulaire.
    Après l'enregistrement : message de confirmation et retour au tableau de bord (route tableau_de_bord).
    Gabarit : projets/projet_creer.html (écran : carte J2).
    """
    if request.method == "POST":
        form = ProjetForm(request.POST)
        if form.is_valid():
            projet = form.save(commit=False)
            projet.gestionnaire = request.user
            projet.save()
            messages.success(request, f"Projet {projet.code_projet} créé.")
            # Redirection après l'envoi : un rechargement ne recrée pas le projet.
            return redirect("tableau_de_bord")
    else:
        form = ProjetForm()

    return render(request, "projets/projet_creer.html", {"form": form})
