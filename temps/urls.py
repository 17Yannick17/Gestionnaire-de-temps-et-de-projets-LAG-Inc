# Routes de l'application « temps », incluses sous le préfixe temps/ par config/urls.py.
# Les noms (name=...) sont ceux du contrat docs/sprint4/contrat_ecrans.md : les gabarits les utilisent avec {% url %}.
from django.urls import path

from . import vues_approbation, vues_feuille

urlpatterns = [
    # Côté développeur
    path("feuille/", vues_feuille.feuille_temps, name="feuille_temps"),
    path("feuille/<int:annee>/<int:semaine>/", vues_feuille.feuille_semaine, name="feuille_semaine"),
    path("feuille/<int:annee>/<int:semaine>/soumettre/", vues_feuille.feuille_soumettre, name="feuille_soumettre"),
    # Côté gestionnaire
    path("approbations/", vues_approbation.approbations, name="approbations"),
    path("feuilles/<int:feuille_id>/", vues_approbation.feuille_detail, name="feuille_detail"),
    path("feuilles/<int:feuille_id>/approuver/", vues_approbation.feuille_approuver, name="feuille_approuver"),
    path("feuilles/<int:feuille_id>/refuser/", vues_approbation.feuille_refuser, name="feuille_refuser"),
]
