from django.urls import path
from . import views

urlpatterns = [
    path(
        "mes-taches/",
        views.taches_liste,
        name="taches_liste"
    ),
    path(
        "tableau-de-bord/",
        views.tableau_de_bord,
        name="tableau_de_bord"
    ),
    path(
        "creer/",
        views.projet_creer,
        name="projet_creer"
    ),
]
