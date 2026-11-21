"""
Vues de la feuille de temps du développeur (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses, droits d'accès et semaine affichée. La grille des saisies, l'enregistrement
et la soumission sont branchés par la carte A3 sur les règles de temps/services.py (carte Y2).
"""

from datetime import date, timedelta

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from comptes.decorateurs import role_requis
from comptes.models import Role

ECRAN_A_VENIR = "ecran_a_venir.html"
# Page de secours provisoire (voir projets/vues_taches.py) ; « titre_ecran » et « cartes » sont à retirer avec elle.
RESERVE_DEVELOPPEUR = "La feuille de temps est réservée aux développeurs."


def _lundi(annee, semaine):
    """Lundi de la semaine ISO demandée ; page introuvable si la semaine n'existe pas (ex. semaine 53)."""
    try:
        return date.fromisocalendar(annee, semaine, 1)
    except ValueError:
        raise Http404("Cette semaine n'existe pas.")


def _semaine_voisine(lundi, decalage_jours):
    annee, semaine, _ = (lundi + timedelta(days=decalage_jours)).isocalendar()
    return {"annee": annee, "semaine": semaine}


@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
def feuille_temps(request):
    """/temps/feuille/ : renvoie vers la semaine en cours."""
    annee, semaine, _ = date.today().isocalendar()
    return redirect("feuille_semaine", annee=annee, semaine=semaine)


@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
def feuille_semaine(request, annee, semaine):
    """Feuille de la semaine : toutes les tâches du développeur, tous projets confondus (US-30 à 37, 43, 44)."""
    lundi = _lundi(annee, semaine)
    # jours : les 7 dates de la semaine, du lundi au dimanche, pour les colonnes de la grille.
    contexte = {
        "annee": annee,
        "semaine": semaine,
        "jours": [lundi + timedelta(days=i) for i in range(7)],
        "semaine_precedente": _semaine_voisine(lundi, -7),
        "semaine_suivante": _semaine_voisine(lundi, 7),
        "titre_ecran": f"Feuille de temps · semaine {semaine}",
        "cartes": "A3 et J3",
    }
    return render(request, ["temps/feuille.html", ECRAN_A_VENIR], contexte)


# role_requis en premier (extérieur) : un visiteur non connecté est d'abord envoyé vers la connexion,
# au lieu de recevoir une erreur 405.
@role_requis(Role.Code.DEVELOPPEUR, message=RESERVE_DEVELOPPEUR)
@require_POST
def feuille_soumettre(request, annee, semaine):
    """Soumettre la semaine au(x) gestionnaire(s) (US-38, US-43)."""
    _lundi(annee, semaine)  # ne sert ici qu'à refuser (404) une semaine qui n'existe pas
    messages.info(request, "La soumission arrive avec la carte A3.")
    return redirect("feuille_semaine", annee=annee, semaine=semaine)
