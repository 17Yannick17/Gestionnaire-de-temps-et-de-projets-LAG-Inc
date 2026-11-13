"""Contrôle d'accès par rôle, vérifié côté serveur (contrat C0, section 4 ; US-62, ENF-SEC-02)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_requis(*codes_permis, message=None):
    """
    Réserve une vue aux rôles donnés.

    - Visiteur non connecté : redirigé vers la connexion (login_required).
    - Rôle non autorisé : PermissionDenied, donc la page templates/403.html,
      qui affiche « message » s'il est fourni.

    Exemple :
        @role_requis(Role.Code.GESTIONNAIRE, message="Seul un gestionnaire peut créer un projet.")
        def projet_creer(request): ...
    """

    def decorateur(vue):
        @wraps(vue)
        def vue_protegee(request, *args, **kwargs):
            if request.user.role.code_role not in codes_permis:
                if message:
                    raise PermissionDenied(message)
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return login_required(vue_protegee)

    return decorateur
