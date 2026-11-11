from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from .models import Tache, Affectation


@login_required
def taches_liste(request):
    if request.user.role.code_role != "DEVELOPPEUR":
        raise PermissionDenied

    taches = (
        Tache.objects
        .filter(
            affectations__utilisateur=request.user,
            affectations__est_active=True,
        )
        .select_related("projet", "tache_parente")
        .prefetch_related(
            Prefetch(
                "affectations",
                queryset=Affectation.objects.filter(
                    est_active=True
                ).select_related("utilisateur"),
                to_attr="affectations_actives"
            )
        )
        .order_by("projet__code_projet", "nom_tache")
    )

    return render(
        request,
        "projets/taches_liste.html",
        {"taches": taches}
    )