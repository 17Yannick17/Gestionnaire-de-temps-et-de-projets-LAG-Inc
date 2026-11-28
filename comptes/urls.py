from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from . import views, vues_admin
from .formulaire_connexion import FormulaireConnexion

urlpatterns = [
    path(
        "inscription/",
        views.inscription,
        name="inscription"
    ),
    path(
        "connexion/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            # Écrans 06 à 08 : compte en attente ou refusé, signalé seulement si le mot de passe est bon.
            authentication_form=FormulaireConnexion,
            # Déjà connecté : renvoyé vers l'accueil, donc vers l'espace de son rôle (carte A1).
            redirect_authenticated_user=True,
        ),
        name="connexion"
    ),
    path(
        "deconnexion/",
        auth_views.LogoutView.as_view(
            next_page="connexion"
        ),
        name="deconnexion"
    ),
    path(
        "utilisateurs/demandes/<int:pk>/approuver/",
        views.demande_approuver,
        name="demande_approuver"
    ),

    path(
        "utilisateurs/demandes/<int:pk>/refuser/",
        views.demande_refuser,
        name="demande_refuser"
    ),
    path(
        "utilisateurs/",
        views.compte_creer,
        name="compte_creer"
    ),
    # Sprint 5 : gestion des comptes par l'administrateur (carte A1 ; contrat : docs/sprint5/contrat_ecrans.md)
    path("utilisateurs/<int:pk>/modifier/", vues_admin.compte_modifier, name="compte_modifier"),
    path("utilisateurs/<int:pk>/mot-de-passe/", vues_admin.compte_mot_de_passe, name="compte_mot_de_passe"),
    path("utilisateurs/<int:pk>/supprimer/", vues_admin.compte_supprimer, name="compte_supprimer"),
    path("utilisateurs/<int:pk>/activer/", vues_admin.compte_activer, name="compte_activer"),
    path("utilisateurs/<int:pk>/role/", vues_admin.compte_role, name="compte_role"),
    # Écrans 45 et 46 (D2) : la personne choisit son nouveau mot de passe par le lien transmis par l'administrateur.
    path(
        "reinitialiser/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(success_url=reverse_lazy("password_reset_complete")),
        name="password_reset_confirm"
    ),
    path("reinitialiser/termine/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]