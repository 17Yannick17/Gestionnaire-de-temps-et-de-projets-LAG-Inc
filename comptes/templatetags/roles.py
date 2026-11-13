"""
Libellés des rôles affichés dans l'interface (carte J2 du Sprint 3).

Décision d'équipe : le code interne des développeurs s'affiche toujours « Développeur ».
Le filtre accepte l'ancien code EMPLOYE comme le nouveau code DEVELOPPEUR,
pour que l'affichage ne dépende pas du nom retenu en base.

Utilisation dans un gabarit :
    {% load roles %}
    {{ user.role|libelle_role }}  ou  {{ "GESTIONNAIRE"|libelle_role }}
"""

from django import template

register = template.Library()

LIBELLES = {
    "ADMIN": "Administrateur",
    "GESTIONNAIRE": "Gestionnaire",
}


@register.filter
def libelle_role(role):
    """Reçoit un objet Role ou un code de rôle ; tout autre code s'affiche « Développeur »."""
    code = getattr(role, "code_role", role)
    return LIBELLES.get(code, "Développeur")
