
import secrets

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib import messages

from .models import Role, Utilisateur
from .forms import CreationCompteForm


# Redirection après connexion
@login_required
def accueil(request):

    role = request.user.role.code_role

    if role == Role.Code.ADMIN:
        return redirect("compte_creer")

    elif role == Role.Code.GESTIONNAIRE:
        return HttpResponse(
            "Bienvenue dans l'espace gestionnaire. "
            "Le tableau de bord sera disponible prochainement."
        )

    elif role == Role.Code.EMPLOYE:
        return redirect("taches_liste")

    raise PermissionDenied(
        "Votre rôle ne permet pas d'accéder à l'application."
    )


# Gestion et création des comptes
@login_required
def compte_creer(request):

    # Accès réservé à l'administrateur
    if request.user.role.code_role != Role.Code.ADMIN:
        raise PermissionDenied(
            "Seul l'administrateur peut gérer les utilisateurs."
        )

    mot_de_passe_temporaire = None

    if request.method == "POST":

        form = CreationCompteForm(request.POST)

        if form.is_valid():

            # Seuls les comptes employé et gestionnaire
            # peuvent être créés depuis ce formulaire.
            role = form.cleaned_data["role"]

            if role.code_role not in [
                Role.Code.EMPLOYE,
                Role.Code.GESTIONNAIRE
            ]:
                form.add_error(
                    "role",
                    "Ce rôle ne peut pas être attribué ici."
                )

            else:
                # Génération du mot de passe temporaire
                mot_de_passe_temporaire = (
                    secrets.token_urlsafe(18)
                )

                # Préparer l'utilisateur sans l'enregistrer
                utilisateur = form.save(commit=False)

                # Hacher le mot de passe
                utilisateur.set_password(
                    mot_de_passe_temporaire
                )

                utilisateur.is_active = True
                utilisateur.is_staff = False
                utilisateur.is_superuser = False

                # Enregistrement dans MySQL
                utilisateur.save()

                messages.success(
                    request,
                    "Le compte utilisateur a été créé avec succès."
                )

                # Réinitialiser le formulaire
                form = CreationCompteForm()

    else:
        form = CreationCompteForm()

    # Récupérer les comptes depuis MySQL
    comptes = (
        Utilisateur.objects
        .select_related("role")
        .order_by("last_name", "first_name")
    )

    total_comptes = comptes.count()

    actifs = comptes.filter(is_active=True).count()
    inactifs = comptes.filter(is_active=False).count()

    repartition = (
        f"{actifs} actif(s) · {inactifs} inactif(s)"
    )

    contexte = {
        "form": form,
        "comptes": comptes,
        "total_comptes": total_comptes,
        "repartition": repartition,
        "mot_de_passe_temporaire": mot_de_passe_temporaire,
    }

    return render(
        request,
        "comptes/compte_creer.html",
        contexte
    )
