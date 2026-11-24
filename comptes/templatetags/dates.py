"""
Typographie française des dates (carte J3 du Sprint 3).

Le premier jour du mois s'écrit « 1er » : « 1er septembre 2026 », et non « 1 septembre 2026 ».
Le filtre se place après le filtre date de Django :
    {% load dates %}
    {{ projet.date_debut|date:"j F Y"|premier }}

Le filtre delai donne le temps restant avant une échéance, comme sur la maquette v3 (écran 29) :
    {{ tache.date_echeance|delai }}  ->  « Dans 3 jours », « Demain », « Aujourd'hui », « En retard de 2 jours »
"""

import re

from django import template
from django.utils import timezone

register = template.Library()


@register.filter
def premier(texte):
    """Remplace un « 1 » en début de date par « 1er » ; tout autre texte est rendu tel quel."""
    return re.sub(r"^1 ", "1er ", str(texte))


@register.filter
def delai(echeance):
    """Temps restant avant une date d'échéance, en jours ; texte vide si la date manque."""
    if not echeance:
        return ""
    jours = (echeance - timezone.localdate()).days
    if jours < 0:
        retard = -jours
        return f"En retard de {retard} jour{'s' if retard > 1 else ''}"
    if jours == 0:
        return "Aujourd'hui"
    if jours == 1:
        return "Demain"
    return f"Dans {jours} jours"


@register.filter
def depuis(moment):
    """Temps écoulé, une seule unité, comme la maquette 13 : « 2 jours » (et non « 2 jours, 3 heures »)."""
    if not moment:
        return ""
    from django.utils.timesince import timesince

    return timesince(moment, depth=1)
