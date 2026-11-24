from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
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
    )
]