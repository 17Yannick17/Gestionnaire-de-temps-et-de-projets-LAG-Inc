from django.urls import path
from . import views

urlpatterns = [
    path(
        "mes-taches/",
        views.taches_liste,
        name="taches_liste"
    ),
]