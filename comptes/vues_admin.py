"""
Gestion des comptes par l'administrateur (Sprint 5). Contrat : routes et variables des écrans 19 à 22 de Julien.

Carte A1 : adresses et droits d'accès. Carte A2 : formulaires et actions, branchés sur les règles de
comptes/services.py (carte Y1). Les fenêtres 19 à 22 s'ouvrent par-dessus la liste des comptes : chaque vue
reprend donc le contexte de la liste (contexte_comptes) et ajoute « cible », le compte visé.
Les services revérifient les droits ; une règle qui refuse lève ValidationError, dont la vue affiche le message.
"""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.views.decorators.http import require_POST

from projets.models import Affectation
from temps.models import FeuilleTemps, SaisieTemps

from . import services
from .decorateurs import role_requis
from .forms import CompteForm
from .models import Role, Utilisateur
from .views import contexte_comptes

ADMIN_SEUL = "Seul l'administrateur peut gérer les comptes."
# Libellés affichés (contrat C0) : le libellé du modèle Role n'a pas d'accent à « Développeur ».
LIBELLES_ROLES = {Role.Code.ADMIN: "Administrateur", Role.Code.GESTIONNAIRE: "Gestionnaire", Role.Code.DEVELOPPEUR: "Développeur"}


# ---- Outils communs ----


def _cible(pk):
    """Le compte visé : un compte de la liste (demande approuvée). Une demande en attente se traite dans l'onglet Demandes."""
    return get_object_or_404(
        Utilisateur.objects.select_related("role"), pk=pk, statut_demande=Utilisateur.StatutDemande.APPROUVEE
    )


def _fenetre(request, gabarit, cible, **variables):
    """Rend une fenêtre (écrans 19 à 22) par-dessus l'onglet Comptes de la liste."""
    contexte = {**contexte_comptes(request, onglet="comptes"), "cible": cible, **variables}
    return render(request, gabarit, contexte)


def _texte(erreur):
    return " ".join(erreur.messages)


def _reporter_erreurs(form, erreur):
    """Recopie dans le formulaire une erreur levée par un service : sous le champ concerné, sinon en haut."""
    if hasattr(erreur, "error_dict"):
        for champ, textes in erreur.message_dict.items():
            form.add_error(champ if champ in form.fields else None, textes)
    else:
        form.add_error(None, erreur.messages)


def _nom(compte):
    return f"{compte.first_name} {compte.last_name}".strip() or compte.email


# ---- Écran 19 · Modifier un compte ----


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_modifier(request, pk):
    """Écran 19 · Modifier le nom, le prénom ou le courriel d'un compte (US-52, US-53, US-54)."""
    cible = _cible(pk)
    if request.method == "POST":
        # Le formulaire travaille sur une copie : en cas d'erreur, l'en-tête de la fenêtre garde le nom enregistré.
        form = CompteForm(request.POST, instance=_cible(pk))
        if form.is_valid():
            try:
                services.modifier_compte(acteur=request.user, cible=cible, **form.cleaned_data)
            except ValidationError as erreur:
                _reporter_erreurs(form, erreur)
            else:
                messages.success(request, f"Compte de {form.cleaned_data['first_name']} {form.cleaned_data['last_name']} modifié.")
                return redirect("compte_creer")
    else:
        form = CompteForm(instance=cible)
    return _fenetre(request, "comptes/compte_modifier.html", cible, form=form)


# ---- Écran 20 · Mot de passe (lien de réinitialisation, décision D2) ----


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_mot_de_passe(request, pk):
    """
    Écran 20 · Réinitialiser le mot de passe (US-57). L'application n'envoie pas de courriel (D2) :
    l'ancien mot de passe devient inutilisable, puis le lien s'affiche et l'administrateur le transmet.
    La personne choisit son nouveau mot de passe sur l'écran 45 (route password_reset_confirm, vue de Django).
    """
    cible = _cible(pk)
    if request.method != "POST":
        return _fenetre(request, "comptes/compte_mot_de_passe.html", cible)
    try:
        compte = services.preparer_reinitialisation(acteur=request.user, cible=cible)
    except ValidationError as erreur:
        messages.error(request, _texte(erreur))
        return redirect("compte_creer")
    # Le jeton est créé APRÈS le changement de mot de passe : il dépend du hachage enregistré.
    uid = urlsafe_base64_encode(force_bytes(compte.pk))
    lien = request.build_absolute_uri(
        reverse("password_reset_confirm", args=[uid, default_token_generator.make_token(compte)])
    )
    return _fenetre(request, "comptes/compte_mot_de_passe.html", compte, lien_reinitialisation=lien)


# ---- Écrans 21 et 22 · Supprimer un compte ----


def _liens(cible):
    """Données liées au compte, affichées par les écrans 21 et 22."""
    heures = SaisieTemps.objects.filter(feuille__employe=cible).aggregate(total=Sum("heures_travaillees"))["total"]
    return {
        "heures_saisies": heures or Decimal("0"),
        "taches_affectees": Affectation.objects.filter(utilisateur=cible).values("tache").distinct().count(),
        "projets_geres": cible.projets_geres.count(),
        # Ses propres feuilles approuvées, et celles qu'il a approuvées comme gestionnaire.
        "feuilles_approuvees": FeuilleTemps.objects.filter(
            Q(employe=cible) | Q(approbateur=cible), statut=FeuilleTemps.Statut.APPROUVEE
        ).count(),
    }


def _ecran_suppression(request, cible, motif_refus=None):
    if motif_refus is None:
        motif_refus = services.motif_refus_suppression(acteur=request.user, cible=cible)
    return _fenetre(
        request, "comptes/compte_supprimer.html", cible,
        liens=_liens(cible),
        motif_refus=motif_refus,
        # « Désactiver le compte » n'est proposé que si la désactivation serait acceptée.
        peut_desactiver=cible.is_active and not services.motif_refus_desactivation(acteur=request.user, cible=cible),
    )


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
def compte_supprimer(request, pk):
    """Écrans 21 et 22 · Supprimer un compte, refusé s'il a des données liées (US-58)."""
    cible = _cible(pk)
    if request.method != "POST":
        return _ecran_suppression(request, cible)
    nom = _nom(cible)
    try:
        services.supprimer_compte(acteur=request.user, cible=cible)
    except ValidationError as erreur:
        # La suppression a été refusée entre l'ouverture de la fenêtre et l'envoi : écran 22 avec la raison.
        return _ecran_suppression(request, cible, motif_refus=_texte(erreur))
    messages.success(request, f"Compte de {nom} supprimé.")
    return redirect("compte_creer")


# ---- Actions de la liste (écran 12) ----


# role_requis en premier (extérieur) : un visiteur est envoyé vers la connexion avant de recevoir une erreur 405.
@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
@require_POST
def compte_activer(request, pk):
    """Désactiver ou réactiver un compte depuis la liste ou l'écran 22 (US-55, US-56). Formulaire POST sans champ."""
    cible = _cible(pk)
    actif = not cible.is_active
    try:
        services.changer_activation(acteur=request.user, cible=cible, actif=actif)
    except ValidationError as erreur:
        messages.error(request, _texte(erreur))
    else:
        etat = "réactivé" if actif else "désactivé : la personne ne peut plus se connecter, ses données sont conservées"
        messages.success(request, f"Compte de {_nom(cible)} {etat}.")
    return redirect("compte_creer")


@role_requis(Role.Code.ADMIN, message=ADMIN_SEUL)
@require_POST
def compte_role(request, pk):
    """Changer le rôle d'un compte depuis le menu de la liste (US-64). Champ : role."""
    cible = _cible(pk)
    try:
        compte = services.changer_role(acteur=request.user, cible=cible, nouveau_role=request.POST.get("role", ""))
    except ValidationError as erreur:
        messages.error(request, _texte(erreur))
    else:
        messages.success(request, f"Rôle de {_nom(compte)} : {LIBELLES_ROLES.get(compte.role.code_role, compte.role.code_role)}.")
    return redirect("compte_creer")
