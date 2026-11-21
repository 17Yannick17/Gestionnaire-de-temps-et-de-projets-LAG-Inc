"""
Vues des tâches (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses, droits d'accès et données de base. Les vues sont encore « vides » :
la création, l'affectation, l'arbre, le Kanban et le changement de statut sont branchés
par la carte A2 sur les règles de projets/services.py (carte Y1).

Chaque vue affiche le gabarit de Julien s'il existe, sinon la page ecran_a_venir.html :
render() prend le premier gabarit trouvé dans la liste.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .acces import exiger, peut_consulter_projet, peut_consulter_tache, peut_modifier_projet
from .models import Projet, Tache

# Page de secours provisoire. Les clés « titre_ecran » et « cartes » des contextes ne servent qu'à elle :
# à retirer, avec cette page, quand les gabarits de Julien sont fusionnés.
ECRAN_A_VENIR = "ecran_a_venir.html"


def _identifiant(valeur):
    """Un identifiant reçu dans l'adresse (?parent=) : un nombre, sinon page introuvable."""
    if valeur is None or not str(valeur).isdigit():
        raise Http404
    return int(valeur)


def _retour(request, defaut):
    """Revient à l'adresse « next » envoyée par le formulaire si elle est sûre, sinon à defaut."""
    # Vérification de l'adresse : un « next » piégé ne doit pas renvoyer l'utilisateur vers un autre site.
    suivant = request.POST.get("next")
    if suivant and url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        return redirect(suivant)
    return redirect(defaut)


@login_required
def tache_creer(request, projet_id):
    """Nouvelle tâche ou sous-tâche (US-10, US-14). ?parent=<id> : sous-tâche de cette tâche."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_modifier_projet(request.user, projet), "Seul le gestionnaire de ce projet peut y ajouter des tâches.")

    # La tâche parente doit appartenir au même projet, sinon on pourrait rattacher une tâche à l'arbre d'un autre projet.
    parent = None
    if "parent" in request.GET:
        parent = get_object_or_404(Tache, pk=_identifiant(request.GET["parent"]), projet=projet)

    contexte = {"projet": projet, "parent": parent, "titre_ecran": "Nouvelle tâche", "cartes": "A2 et J1"}
    return render(request, ["projets/tache_creer.html", ECRAN_A_VENIR], contexte)


@login_required
def tache_detail(request, tache_id):
    """Fiche d'une tâche (US-12, US-18, US-46)."""
    # select_related : lit la tâche, son projet et sa tâche parente en une seule requête.
    tache = get_object_or_404(Tache.objects.select_related("projet", "tache_parente"), pk=tache_id)
    exiger(peut_consulter_tache(request.user, tache), "Cette tâche ne vous est pas affectée.")

    contexte = {
        "tache": tache,
        "projet": tache.projet,
        "peut_modifier": peut_modifier_projet(request.user, tache.projet),
        "titre_ecran": tache.nom_tache,
        "cartes": "A2 et J1",
    }
    return render(request, ["projets/tache_detail.html", ECRAN_A_VENIR], contexte)


@login_required
def tache_affectations(request, tache_id):
    """Affecter ou retirer des développeurs (US-17, US-18)."""
    tache = get_object_or_404(Tache.objects.select_related("projet"), pk=tache_id)
    exiger(peut_modifier_projet(request.user, tache.projet), "Seul le gestionnaire de ce projet peut affecter ses tâches.")

    contexte = {"tache": tache, "projet": tache.projet, "titre_ecran": "Affectation des développeurs", "cartes": "A2 et J1"}
    return render(request, ["projets/tache_affectations.html", ECRAN_A_VENIR], contexte)


@login_required
@require_POST
def tache_statut(request, tache_id):
    """Changer le statut d'une tâche (US-15), depuis la fiche ou le Kanban. Champs : statut, next."""
    tache = get_object_or_404(Tache.objects.select_related("projet"), pk=tache_id)
    # Le droit est vérifié côté serveur : cacher le bouton dans le gabarit ne suffit pas à protéger la route.
    exiger(peut_modifier_projet(request.user, tache.projet), "Seul le gestionnaire de ce projet peut changer le statut de ses tâches.")

    messages.info(request, "Le changement de statut arrive avec la carte A2.")
    return _retour(request, defaut=reverse("tache_detail", args=[tache.pk]))


@login_required
def projet_arborescence(request, projet_id):
    """Tâches et sous-tâches du projet, avec les heures sans double comptage (US-11, US-28)."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_consulter_projet(request.user, projet), "L'arborescence d'un projet est réservée aux gestionnaires.")

    contexte = {
        "projet": projet,
        "peut_modifier": peut_modifier_projet(request.user, projet),
        "titre_ecran": f"Arborescence · {projet.code_projet}",
        "cartes": "A2 et J2",
    }
    return render(request, ["projets/arborescence.html", ECRAN_A_VENIR], contexte)


@login_required
def projet_kanban(request, projet_id):
    """Tâches du projet en quatre colonnes par statut (US-25)."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_consulter_projet(request.user, projet), "Le Kanban d'un projet est réservé aux gestionnaires.")

    contexte = {
        "projet": projet,
        "peut_modifier": peut_modifier_projet(request.user, projet),
        "titre_ecran": f"Kanban · {projet.code_projet}",
        "cartes": "A2 et J2",
    }
    return render(request, ["projets/kanban.html", ECRAN_A_VENIR], contexte)
