from django.urls import path
from . import views, vues_taches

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
    # Écran Projets (PNG 23 de la maquette v3)
    path("", views.projets_liste, name="projets_liste"),
    path(
        "creer/",
        views.projet_creer,
        name="projet_creer"
    ),
    # Sprint 4 : tâches (carte A1 ; contrat : docs/sprint4/contrat_ecrans.md)
    path("<int:projet_id>/taches/creer/", vues_taches.tache_creer, name="tache_creer"),
    path("taches/<int:tache_id>/", vues_taches.tache_detail, name="tache_detail"),
    path("taches/<int:tache_id>/affectations/", vues_taches.tache_affectations, name="tache_affectations"),
    path("taches/<int:tache_id>/statut/", vues_taches.tache_statut, name="tache_statut"),
    path("<int:projet_id>/arborescence/", vues_taches.projet_arborescence, name="projet_arborescence"),
    path("<int:projet_id>/kanban/", vues_taches.projet_kanban, name="projet_kanban"),
]
