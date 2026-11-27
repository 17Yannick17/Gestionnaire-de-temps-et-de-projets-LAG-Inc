"""
Gestion des comptes par l'administrateur (Sprint 5). Contrat : docs/sprint5/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès. Les fenêtres 19 à 22 de Julien s'ouvrent par-dessus la liste des comptes :
chaque vue reprend donc le contexte de la liste (contexte_comptes) et ajoute « cible », le compte visé.
Carte A2 : formulaires et actions, branchés sur les règles de comptes/services.py (carte Y1).
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorateurs import role_requis
from .models import Role, Utilisateur
from .views import contexte_comptes

ADMIN_SEUL = "Seul l'administrateur peut gérer les comptes."


def _cible(pk):
    """Le compte visé : un compte de la liste (demande approuvée). Une demande en attente se traite dans l'onglet Demandes."""
    return get_object_or_404(
        Utilisateur.objects.select_related("role"), pk=pk, statut_demande=Utilisateur.StatutDemande.APPROUVEE
    )


def _fenetre(request, gabarit, cible, **variables):
    """Rend une fenêtre (écrans 19 à 22) par-dessus l'onglet Comptes de la liste."""
    contexte = {**contexte_comptes(request, onglet="comptes"), "cible": cible, **variables}
    return render(request, gabarit, contexte)


def _a_venir(request, action):
    # Provisoire (A1) : la vraie action arrive avec la carte A2.
    messages.info(request, f"{action} arrive avec la carte A2.")
    return redirect("compte_creer")


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_modifier(request, pk):
    """Écran 19 · Modifier le nom, le prénom ou le courriel d'un compte (US-52, US-53, US-54)."""
    cible = _cible(pk)
    if request.method == "POST":
        return _a_venir(request, "La modification du compte")
    return _fenetre(request, "comptes/compte_modifier.html", cible)


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_mot_de_passe(request, pk):
    """Écran 20 · Réinitialiser le mot de passe d'un compte (US-57)."""
    cible = _cible(pk)
    if request.method == "POST":
        return _a_venir(request, "La réinitialisation du mot de passe")
    return _fenetre(request, "comptes/compte_mot_de_passe.html", cible)


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_supprimer(request, pk):
    """Écrans 21 et 22 · Supprimer un compte, refusé s'il a des données liées (US-58)."""
    cible = _cible(pk)
    if request.method == "POST":
        return _a_venir(request, "La suppression du compte")
    return _fenetre(request, "comptes/compte_supprimer.html", cible)


# role_requis en premier (extérieur) : un visiteur est envoyé vers la connexion avant de recevoir une erreur 405.
@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
@require_POST
def compte_activer(request, pk):
    """Désactiver ou réactiver un compte depuis la liste (US-55, US-56). Formulaire POST sans champ."""
    _cible(pk)
    return _a_venir(request, "L'activation ou la désactivation")


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
@require_POST
def compte_role(request, pk):
    """Changer le rôle d'un compte depuis le menu de la liste (US-64). Champ : role."""
    _cible(pk)
    return _a_venir(request, "Le changement de rôle")
