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
from django.conf import settings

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


VOYELLES = "aeiouàâäéèêëîïôöûü"


@register.filter
def de_nom(nom):
    """
    Complément « de » devant un nom, élidé devant une voyelle (carte J1 du Sprint 5, écrans 20 à 22) :
    « de Julien Zongo », « d'Arda Guler », « de Yannick Hien ». Même règle que la maquette.
    """
    nom = str(nom or "").strip()
    if nom[:1].lower() in VOYELLES:
        return f"d'{nom}"
    return f"de {nom}"


@register.simple_tag
def jours_lien_reinitialisation():
    """
    Durée de validité d'un lien de réinitialisation, en jours entiers (écran 20, décision D2 du Sprint 5).
    Lue dans le réglage PASSWORD_RESET_TIMEOUT de Django (3 jours par défaut) ; au moins 1.
    """
    return max(1, int(settings.PASSWORD_RESET_TIMEOUT) // 86400)
