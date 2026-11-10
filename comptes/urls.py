"""
Routes de l'application comptes (contrat C0, section 3).
Incluses par config/urls.py (carte A1b) avec :
    path("comptes/", include("comptes.urls")),
ce qui donne l'adresse /comptes/creer/ pour la route compte_creer.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("creer/", views.compte_creer, name="compte_creer"),
]
