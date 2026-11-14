from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from .forms import InscriptionForm
from .forms import CreationCompteForm
from .models import Role, Utilisateur


def _compter(nombre, singulier, pluriel):
    """Accord en français : 0 et 1 restent au singulier."""
    return f"{nombre} {pluriel if nombre > 1 else singulier}"


# Espace de chaque rôle : la page où l'accueil envoie un utilisateur connecté (contrat C0, section 3).
ESPACE_PAR_ROLE = {
    Role.Code.ADMIN: "compte_creer",
    Role.Code.GESTIONNAIRE: "tableau_de_bord",
    Role.Code.DEVELOPPEUR: "taches_liste",
}


def accueil(request):
    """
    Adresse « / » (carte A1).
    Visiteur : page d'accueil publique, avec les liens vers la connexion et l'inscription.
    Utilisateur connecté : redirigé vers l'espace de son rôle.
    C'est aussi la page où la connexion renvoie (LOGIN_REDIRECT_URL = "accueil").
    """
    if not request.user.is_authenticated:
        return render(request, "accueil.html")

    espace = ESPACE_PAR_ROLE.get(request.user.role.code_role)
    if espace is None:
        raise PermissionDenied("Votre rôle ne permet pas d'accéder à l'application.")
    return redirect(espace)


@login_required
def compte_creer(request):
    """
    Écran Utilisateurs (maquette v5, écran 04) : liste des comptes et création d'un compte (carte J3).
    US-50, US-51, US-52, US-63.
    """
    # Réservé à l'administrateur (US-62, ENF-SEC-02).
    if request.user.role.code_role != Role.Code.ADMIN:
        raise PermissionDenied("Seul l'administrateur peut gérer les utilisateurs.")

    if request.method == "POST":
        form = CreationCompteForm(request.POST)
        if form.is_valid():
            utilisateur = form.save()
            messages.success(
                request,
                f"Compte de {utilisateur.first_name} {utilisateur.last_name} créé.",
            )
            # Redirection après l'envoi : un rechargement ne recrée pas le compte.
            return redirect("compte_creer")
    else:
        form = CreationCompteForm()

    comptes = Utilisateur.objects.select_related("role").order_by("last_name", "first_name")
    nombres = {code: 0 for code in Role.Code.values}
    for compte in comptes:
        nombres[compte.role.code_role] += 1

    contexte = {
        "form": form,
        "comptes": comptes,
        "total_comptes": _compter(len(comptes), "compte", "comptes"),
        "repartition": " · ".join([
            _compter(nombres[Role.Code.ADMIN], "administrateur", "administrateurs"),
            _compter(nombres[Role.Code.GESTIONNAIRE], "gestionnaire", "gestionnaires"),
            _compter(nombres[Role.Code.DEVELOPPEUR], "employé", "employés"),
        ]),
    }
    return render(request, "comptes/compte_creer.html", contexte)

def inscription(request):

    if request.user.is_authenticated:
        return redirect("accueil")

    if request.method == "POST":
        form = InscriptionForm(request.POST)

        if form.is_valid():

            utilisateur = form.save(commit=False)

            # Rôle provisoire, attribué automatiquement
            utilisateur.role = Role.objects.get(
                code_role=Role.Code.DEVELOPPEUR
            )

            # Le compte attend l'activation
            utilisateur.is_active = False
            utilisateur.is_staff = False
            utilisateur.is_superuser = False

            utilisateur.save()

            # Le gabarit affiche le récapitulatif (nom, courriel, date de création).
            return render(
                request,
                "registration/inscription_reussie.html",
                {"utilisateur": utilisateur},
            )

    else:
        form = InscriptionForm()

    return render(
        request,
        "registration/inscription.html",
        {"form": form}
    )