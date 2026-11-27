from django.urls import path
from . import views, vues_modeles, vues_projets, vues_taches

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
    # Sprint 5 : modifier ou supprimer un projet, modifier une tâche, modèles (carte A1 ; contrat : docs/sprint5/contrat_ecrans.md)
    path("<int:projet_id>/modifier/", vues_projets.projet_modifier, name="projet_modifier"),
    path("<int:projet_id>/supprimer/", vues_projets.projet_supprimer, name="projet_supprimer"),
    path("taches/<int:tache_id>/modifier/", vues_taches.tache_modifier, name="tache_modifier"),
    path("modeles/", vues_modeles.modeles_liste, name="modeles_liste"),
    path("modeles/<int:modele_id>/supprimer/", vues_modeles.modele_supprimer, name="modele_supprimer"),
    path("<int:projet_id>/modele/", vues_modeles.projet_modele, name="projet_modele"),
]
