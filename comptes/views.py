from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.db import transaction
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404
from django.urls import reverse

from .forms import InscriptionForm
from django.http import HttpResponseNotAllowed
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

    # La création directe de comptes est interdite.
    # Cette page sert uniquement à consulter les comptes
    # et à traiter les demandes d'inscription.
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    return render(request, "comptes/compte_creer.html", contexte_comptes(request))


def contexte_comptes(request, onglet=None):
    """
    Données de l'écran Utilisateurs : onglets Comptes, Demandes et Historique.
    Partagées avec les fenêtres 19 à 22 (comptes/vues_admin.py, Sprint 5), qui s'ouvrent par-dessus l'onglet Comptes.
    """
    # Sprint 3 (cartes J2 et Y2, maquette v3 écrans 12, 13 et 17) : onglets Comptes et Demandes.
    # Demandes : comptes inactifs au statut En attente. Comptes : comptes au statut Approuvée.
    # Un compte refusé n'apparaît dans aucun des deux onglets (ses données sont conservées).
    tous = Utilisateur.objects.select_related("role")

    demandes = list(
        tous.filter(
            statut_demande=Utilisateur.StatutDemande.EN_ATTENTE,
            is_active=False
        ).order_by("date_joined")
    )

    # Ordre de la maquette 12 : administrateur, gestionnaires, développeurs ; comptes inactifs en dernier.
    rang_role = {Role.Code.ADMIN: 0, Role.Code.GESTIONNAIRE: 1}
    comptes = sorted(
        tous.filter(statut_demande=Utilisateur.StatutDemande.APPROUVEE),
        key=lambda c: (not c.is_active, rang_role.get(c.role.code_role, 2), c.date_joined, c.pk),
    )

    # Onglet Historique (maquette 18) : demandes déjà décidées, la plus récente en premier.
    # La date, l'auteur et le motif de la décision ne sont pas encore enregistrés en base.
    historique = list(
        tous.filter(
            statut_demande__in=[Utilisateur.StatutDemande.APPROUVEE, Utilisateur.StatutDemande.REFUSEE],
            is_superuser=False,
        ).order_by("-date_joined")
    )

    nombres = {"ADMIN": 0, "GESTIONNAIRE": 0, "AUTRE": 0}
    for compte in comptes:
        code = compte.role.code_role
        nombres[code if code in nombres else "AUTRE"] += 1

    # Onglet demandé par ?onglet=demandes ; l'onglet Comptes par défaut.
    onglet = onglet or request.GET.get("onglet")
    if onglet not in ("demandes", "historique"):
        onglet = "comptes"

    # Demande affichée : celle choisie par ?demande=<id>, sinon la plus ancienne.
    demande_choisie = demandes[0] if demandes else None
    for demande in demandes:
        if str(demande.pk) == request.GET.get("demande"):
            demande_choisie = demande

    contexte = {
        "comptes": comptes,
        "total_comptes": _compter(len(comptes), "compte", "comptes"),
        "repartition": " · ".join([
            _compter(nombres["ADMIN"], "administrateur", "administrateurs"),
            _compter(nombres["GESTIONNAIRE"], "gestionnaire", "gestionnaires"),
            _compter(nombres["AUTRE"], "développeur", "développeurs"),
        ]),
        "onglet": onglet,
        "historique": historique,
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
    return contexte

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

    # Écran 04 de la maquette v3 : un courriel déjà connu est signalé selon l'état du compte.
    courriel_connu = None
    if form.is_bound and form.errors.get("email"):
        compte = Utilisateur.objects.filter(email__iexact=(request.POST.get("email") or "").strip()).first()
        if compte is not None:
            en_attente = compte.statut_demande == Utilisateur.StatutDemande.EN_ATTENTE and not compte.is_active
            courriel_connu = "en_attente" if en_attente else "existant"

    return render(
        request,
        "registration/inscription.html",
        {"form": form, "courriel_connu": courriel_connu}
    )

def _de(prenom):
    """Élision française : « d'Arda Guler », mais « de Kadiata Ba »."""
    return "d'" if prenom[:1].lower() in "aeiouàâäéèêëîïôöûü" and prenom else "de "


def _suivante():
    """Fin du message après une décision (maquette 16) : « Demande suivante : Kadiata Ba. », s'il en reste une."""
    suivante = Utilisateur.objects.filter(
        statut_demande=Utilisateur.StatutDemande.EN_ATTENTE, is_active=False
    ).order_by("date_joined").first()
    return f" Demande suivante : {suivante.first_name} {suivante.last_name}." if suivante else ""


def _retour_demandes():
    """
    Après une décision (ou une erreur), l'administrateur revient sur l'onglet Demandes (carte J3) :
    il voit le message, puis la demande suivante ou l'écran « Aucune demande en attente ».
    """
    return redirect(f"{reverse('compte_creer')}?onglet=demandes")


@login_required
@require_POST
def demande_approuver(request, pk):
    # Seul l'administrateur peut approuver une demande.
    if request.user.role.code_role != Role.Code.ADMIN:
        raise PermissionDenied(
            "Seul l'administrateur peut traiter les demandes de compte."
        )

    # Vérifier le rôle sélectionné.
    code = request.POST.get("role")

    if code not in Role.Code.values:
        messages.error(request, "Veuillez choisir un rôle valide.")
        return _retour_demandes()

    role = Role.objects.filter(code_role=code).first()

    if role is None:
        messages.error(
            request,
            "Le rôle demandé n'existe pas dans la base."
        )
        return _retour_demandes()

    with transaction.atomic():
        utilisateur = get_object_or_404(
            Utilisateur.objects.select_for_update(),
            pk=pk
        )

        # Empêcher de traiter une demande déjà décidée.
        if (
            utilisateur.statut_demande
            != Utilisateur.StatutDemande.EN_ATTENTE
            or utilisateur.is_active
        ):
            messages.error(
                request,
                "Cette demande a déjà été traitée."
            )
            return _retour_demandes()

        # Attribuer le rôle définitif et activer le compte.
        utilisateur.role = role
        utilisateur.is_active = True
        utilisateur.statut_demande = (
            Utilisateur.StatutDemande.APPROUVEE
        )

        utilisateur.save(
            update_fields=[
                "role",
                "is_active",
                "statut_demande",
            ]
        )

    messages.success(
        request,
        f"Compte de {utilisateur.first_name} "
        f"{utilisateur.last_name} approuvé et activé."
        f"{_suivante()}"
    )

    return _retour_demandes()


@login_required
@require_POST
def demande_refuser(request, pk):
    # Vérifier les autorisations.
    if request.user.role.code_role != Role.Code.ADMIN:
        raise PermissionDenied(
            "Seul l'administrateur peut traiter les demandes de compte."
        )

    with transaction.atomic():
        utilisateur = get_object_or_404(
            Utilisateur.objects.select_for_update(),
            pk=pk
        )

        # La demande doit être encore en attente.
        if (
            utilisateur.statut_demande
            != Utilisateur.StatutDemande.EN_ATTENTE
            or utilisateur.is_active
        ):
            messages.error(
                request,
                "Cette demande a déjà été traitée."
            )
            return _retour_demandes()

        # Refuser sans supprimer les données.
        utilisateur.statut_demande = (
            Utilisateur.StatutDemande.REFUSEE
        )
        utilisateur.is_active = False

        utilisateur.save(
            update_fields=[
                "statut_demande",
                "is_active",
            ]
        )

    messages.success(
        request,
        f"Demande {_de(utilisateur.first_name)}{utilisateur.first_name} "
        f"{utilisateur.last_name} refusée. La personne verra le refus en essayant de se connecter."
        f"{_suivante()}"
    )

    return _retour_demandes()
