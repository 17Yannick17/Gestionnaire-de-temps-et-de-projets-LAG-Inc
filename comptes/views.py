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

    # Sprint 3 (carte J2, maquette v3 écrans 12, 13 et 17) : onglets Comptes et Demandes.
    # Demande en attente : compte inactif qui ne s'est jamais connecté (créé par l'inscription publique).
    # Règle provisoire, à remplacer par le statut de demande de la carte Y2 s'il en ajoute un.
    tous = Utilisateur.objects.select_related("role")
    demandes = list(tous.filter(is_active=False, last_login__isnull=True).order_by("date_joined"))
    comptes = list(tous.exclude(pk__in=[d.pk for d in demandes]).order_by("last_name", "first_name"))

    nombres = {"ADMIN": 0, "GESTIONNAIRE": 0, "AUTRE": 0}
    for compte in comptes:
        code = compte.role.code_role
        nombres[code if code in nombres else "AUTRE"] += 1

    # Onglet demandé par ?onglet=demandes ; une erreur du formulaire garde l'onglet Comptes.
    onglet = "demandes" if request.method == "GET" and request.GET.get("onglet") == "demandes" else "comptes"

    # Demande affichée : celle choisie par ?demande=<id>, sinon la plus ancienne.
    demande_choisie = demandes[0] if demandes else None
    for demande in demandes:
        if str(demande.pk) == request.GET.get("demande"):
            demande_choisie = demande

    contexte = {
        "form": form,
        "comptes": comptes,
        "total_comptes": _compter(len(comptes), "compte", "comptes"),
        "repartition": " · ".join([
            _compter(nombres["ADMIN"], "administrateur", "administrateurs"),
            _compter(nombres["GESTIONNAIRE"], "gestionnaire", "gestionnaires"),
            _compter(nombres["AUTRE"], "développeur", "développeurs"),
        ]),
        "onglet": onglet,
        "demandes": demandes,
        "nombre_demandes": len(demandes),
        "demande_choisie": demande_choisie,
        # Rôles proposés à l'approbation ; le premier est coché par défaut (maquette 13).
        "roles_demande": [
            (Role.Code.DEVELOPPEUR, "Développeur", "Saisit ses heures sur les tâches qui lui sont affectées."),
            (Role.Code.GESTIONNAIRE, "Gestionnaire", "Crée les projets et les tâches, approuve les feuilles de temps."),
            (Role.Code.ADMIN, "Administrateur", "Gère les comptes, les rôles et les demandes de compte."),
        ],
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
            utilisateur.statut_demande = (
                Utilisateur.StatutDemande.EN_ATTENTE
            )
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