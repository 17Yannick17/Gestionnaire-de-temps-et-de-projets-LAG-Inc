"""
Filtres d'affichage de la feuille de temps et des approbations (carte J3 du Sprint 4).

Utilisation dans un gabarit : {% load heures %}
  {{ case.heures|heures }}          2.50 donne « 2,5 », 8.00 donne « 8 », None donne « »
  {{ saisies|somme_heures }}        total des heures_travaillees d'une liste de saisies
  {{ feuille|periode_semaine }}     « du 16 au 22 novembre 2026 »
"""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django import template
from django.utils.formats import date_format

register = template.Library()


@register.filter
def heures(valeur):
    """Nombre d'heures sans zéros inutiles, avec la virgule française. Un texte saisi (erreur) est rendu tel quel."""
    if valeur is None or valeur == "":
        return ""
    if isinstance(valeur, str):
        return valeur
    try:
        nombre = Decimal(str(valeur))
    except (InvalidOperation, ValueError):
        return valeur
    if nombre == nombre.to_integral_value():
        texte = str(nombre.quantize(Decimal(1)))
    else:
        texte = format(nombre.normalize(), "f")
    return texte.replace(".", ",")


@register.filter
def somme_heures(saisies):
    """Somme des heures d'une liste de saisies (objets ayant heures_travaillees)."""
    return sum((s.heures_travaillees for s in saisies), Decimal(0))


@register.filter
def periode_semaine(feuille):
    """Dates d'une semaine ISO à partir de feuille.annee et feuille.semaine_numero."""
    try:
        lundi = date.fromisocalendar(feuille.annee, feuille.semaine_numero, 1)
    except (AttributeError, TypeError, ValueError):
        return ""
    dimanche = lundi + timedelta(days=6)
    if lundi.month == dimanche.month:
        debut = date_format(lundi, "j")
    elif lundi.year == dimanche.year:
        debut = date_format(lundi, "j F")
    else:
        debut = date_format(lundi, "j F Y")
    return f"du {debut} au {date_format(dimanche, 'j F Y')}"


@register.filter
def statut_semaine(feuilles):
    """
    Statut d'ensemble de la semaine (badge et étapes de la maquette 31), à partir des feuilles de chaque projet :
    Refusée s'il y en a une, sinon Brouillon, sinon Soumise, sinon Approuvée ; « Aucune feuille » sans feuille.
    """
    codes = {f.statut for f in feuilles or []}
    for code, libelle in (("REFUSEE", "Refusée"), ("BROUILLON", "Brouillon"), ("SOUMISE", "Soumise"), ("APPROUVEE", "Approuvée")):
        if code in codes:
            return {"code": code, "libelle": libelle}
    return {"code": "AUCUNE", "libelle": "Aucune feuille"}


@register.filter
def etat_ligne(ligne, feuilles):
    """
    État d'affichage d'une ligne en lecture seule de la feuille de temps :
      « fermee »    tâche terminée (cases hachurées, maquette 34) ;
      « approuvee » feuille du projet approuvée (chiffres simples, maquette 39) ;
      « soumise »   sinon (cases colorées selon les heures, maquette 34).
    Une ligne modifiable renvoie « ».
    """
    if getattr(ligne, "modifiable", True):
        return ""
    tache = ligne.tache
    if tache.statut_tache == "TERMINEE":
        return "fermee"
    for feuille in feuilles or []:
        if feuille.projet_id == tache.projet_id and feuille.statut == "APPROUVEE":
            return "approuvee"
    return "soumise"
