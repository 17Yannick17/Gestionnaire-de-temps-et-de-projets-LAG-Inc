"""
Typographie française des dates (carte J3 du Sprint 3).

Le premier jour du mois s'écrit « 1er » : « 1er septembre 2026 », et non « 1 septembre 2026 ».
Le filtre se place après le filtre date de Django :
    {% load dates %}
    {{ projet.date_debut|date:"j F Y"|premier }}
"""

import re

from django import template

register = template.Library()


@register.filter
def premier(texte):
    """Remplace un « 1 » en début de date par « 1er » ; tout autre texte est rendu tel quel."""
    return re.sub(r"^1 ", "1er ", str(texte))
