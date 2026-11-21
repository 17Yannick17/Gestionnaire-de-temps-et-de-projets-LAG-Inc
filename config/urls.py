from django.contrib import admin
from django.urls import path, include
from comptes.views import accueil

urlpatterns = [
    path("", accueil, name="accueil"),
    path("admin/", admin.site.urls),
    path("comptes/", include("comptes.urls")),
    path("projets/", include("projets.urls")),
    path("temps/", include("temps.urls")),
]