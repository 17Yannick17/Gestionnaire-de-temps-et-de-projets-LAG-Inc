from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path(
        "inscription/",
        views.inscription,
        name="inscription"
    ),
    path(
        "connexion/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html"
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
        "utilisateurs/",
        views.compte_creer,
        name="compte_creer"
    )
]