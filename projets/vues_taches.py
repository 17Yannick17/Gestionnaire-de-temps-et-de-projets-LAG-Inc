"""
Vues des tâches (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès. Carte A2 : données des écrans et actions.
Les règles métier (création, statut, affectation, arbre et heures) sont dans projets/services.py (carte Y1).
Chaque vue vérifie l'accès, lit la requête, appelle le service et choisit la page suivante ;
les services revérifient les droits.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import DecimalField, F, Prefetch, Sum, Value
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from comptes.models import Role, Utilisateur
from temps.models import SaisieTemps

from . import services
from .acces import exiger, peut_consulter_projet, peut_consulter_tache, peut_modifier_projet
from .forms_taches import TacheForm, TacheModifierForm
from .models import Affectation, Projet, Tache

# Ordre des colonnes du Kanban fixé par le contrat (le gabarit de Julien peut les réordonner comme la maquette).
ORDRE_KANBAN = [Tache.Statut.EN_ATTENTE, Tache.Statut.ACTIVE, Tache.Statut.EN_REVISION, Tache.Statut.TERMINEE]


@dataclass
class Colonne:
    """Une colonne du Kanban : un statut et ses tâches."""

    code: str
    libelle: str
    taches: list


# ---- Outils communs ----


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


def _texte(erreur):
    """Le texte d'une erreur levée par un service, pour un message affiché en haut de la page."""
    return " ".join(erreur.messages)


def _reporter_erreurs(form, erreur):
    """Recopie dans le formulaire une erreur levée par un service : sous le champ concerné, sinon en haut."""
    if hasattr(erreur, "error_dict"):
        for champ, textes in erreur.message_dict.items():
            form.add_error(champ if champ in form.fields else None, textes)
    else:
        form.add_error(None, erreur.messages)


def _affectations_actives(tache):
    return list(
        tache.affectations.filter(est_active=True).select_related("utilisateur").order_by("date_affectation", "pk")
    )


def _trouver(noeuds, tache_id, chemin=()):
    """Cherche une tâche dans l'arbre ; renvoie son nœud et ses tâches parentes, de la plus haute à la directe."""
    for noeud in noeuds:
        if noeud.tache.pk == tache_id:
            return noeud, list(chemin)
        resultat = _trouver(noeud.enfants, tache_id, (*chemin, noeud.tache))
        if resultat:
            return resultat
    return None


def _nom(utilisateur):
    return f"{utilisateur.first_name} {utilisateur.last_name}".strip() or utilisateur.email


# ---- Nouvelle tâche ----


@login_required
def tache_creer(request, projet_id):
    """Nouvelle tâche ou sous-tâche (US-10, US-14). ?parent=<id> : sous-tâche de cette tâche."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_modifier_projet(request.user, projet), "Seul le gestionnaire de ce projet peut y ajouter des tâches.")

    # La tâche parente doit appartenir au même projet, sinon on pourrait rattacher une tâche à l'arbre d'un autre projet.
    # Maquette 27 : elle vient de la liste « Lot parent » (champ parent du formulaire) ou de l'adresse (?parent=).
    parent = None
    if request.method == "POST" and "parent" in request.POST:
        choix_parent = request.POST["parent"]
    else:
        choix_parent = request.GET.get("parent")
    if choix_parent:
        parent = get_object_or_404(Tache, pk=_identifiant(choix_parent), projet=projet)

    developpeurs = list(
        Utilisateur.objects.filter(is_active=True, role__code_role=Role.Code.DEVELOPPEUR).order_by("first_name", "last_name")
    )
    if request.method == "POST":
        form = TacheForm(request.POST)
        if form.is_valid():
            try:
                # Les champs du formulaire portent les noms des paramètres de creer_tache (Y1).
                tache = services.creer_tache(acteur=request.user, projet=projet, parent=parent, **form.cleaned_data)
            except ValidationError as erreur:
                _reporter_erreurs(form, erreur)
            else:
                # Équipe choisie à la création (maquette 27) : mêmes règles que l'écran Affectation (Y1).
                choisis = {int(i) for i in request.POST.getlist("developpeurs") if i.isdigit()}
                for developpeur in developpeurs:
                    if developpeur.pk in choisis:
                        try:
                            services.affecter(acteur=request.user, tache=tache, developpeur=developpeur)
                        except ValidationError as erreur:
                            messages.error(request, _texte(erreur))
                messages.success(request, f"Tâche « {tache.nom_tache} » créée.")
                return redirect("tache_detail", tache_id=tache.pk)
    else:
        form = TacheForm()

    contexte = {
        "projet": projet,
        "parent": parent,
        "form": form,
        "lots": _lots(projet),
        "developpeurs": developpeurs,
        "developpeurs_choisis": [int(i) for i in request.POST.getlist("developpeurs") if i.isdigit()],
    }
    return render(request, "projets/tache_creer.html", contexte)


def _lots(projet):
    """
    Tâches qui peuvent recevoir une sous-tâche (non terminées), pour la liste « Lot parent » de la maquette 27,
    avec leur numéro WBS, le numéro de la prochaine sous-tâche, et l'estimé et le réel du lot (carte « Impact sur le lot »).
    """
    from .templatetags.projet_vues import numeroter

    racines, _ = services.arbre_du_projet(projet)
    lots = []

    def parcourir(noeuds):
        for noeud in noeuds:
            if noeud.tache.statut_tache != Tache.Statut.TERMINEE:
                lots.append({
                    "tache": noeud.tache,
                    "code": noeud.code_wbs,
                    "niveau": noeud.niveau,
                    "prochain_code": f"{noeud.code_wbs}.{len(noeud.enfants) + 1}",
                    "estime": noeud.estime_total,
                    "reel": noeud.heures_saisies,
                })
            parcourir(noeud.enfants)

    noeuds = numeroter(racines, projet)
    parcourir(noeuds)
    return {"liste": lots, "prochain_code_racine": str(len(noeuds) + 1)}


# ---- Fiche d'une tâche ----

@login_required
def tache_detail(request, tache_id):
    tache = get_object_or_404(
        Tache.objects.select_related("projet", "tache_parente"),
        pk=tache_id
    )

    exiger(
        peut_consulter_tache(request.user, tache),
        "Cette tâche ne vous est pas affectée."
    )

    projet = tache.projet
    acces_projet = peut_consulter_projet(request.user, projet)

    racines, _ = services.arbre_du_projet(projet)
    noeud, chemin = _trouver(racines, tache.pk)

    sous_taches = sorted(
        (enfant.tache for enfant in noeud.enfants),
        key=lambda t: t.pk
    )

    heures_saisies = noeud.heures_saisies
    parent_visible = tache.tache_parente

    if not acces_projet:
        ids_autorises = set(
            Affectation.objects.filter(
                utilisateur=request.user,
                est_active=True,
                tache__projet=projet
            ).values_list("tache_id", flat=True)
        )

        chemin = [
            parent for parent in chemin
            if parent.pk in ids_autorises
        ]

        sous_taches = [
            sous for sous in sous_taches
            if sous.pk in ids_autorises
        ]

        if tache.tache_parente_id not in ids_autorises:
            parent_visible = None

        ids_branche = set()
        pile = [noeud]

        while pile:
            courant = pile.pop()
            ids_branche.add(courant.tache.pk)
            pile.extend(courant.enfants)

        heures_saisies = (
            SaisieTemps.objects.filter(
                tache_id__in=ids_branche & ids_autorises
            ).aggregate(
                total=Sum("heures_travaillees")
            )["total"] or Decimal("0")
        )

    contexte = {
        "tache": tache,
        "projet": projet,
        "acces_projet": acces_projet,
        "peut_modifier": peut_modifier_projet(
            request.user, projet
        ),
        "parent_visible": parent_visible,
        "chemin": chemin,
        "sous_taches": sous_taches,
        "affectations": _affectations_actives(tache),
        "heures_saisies": heures_saisies,
        "statuts": Tache.Statut.choices,
        "developpeurs_disponibles": [],
    }

    if contexte["peut_modifier"]:
        deja = [
            a.utilisateur_id
            for a in contexte["affectations"]
        ]

        contexte["developpeurs_disponibles"] = list(
            Utilisateur.objects.filter(
                is_active=True,
                role__code_role=Role.Code.DEVELOPPEUR
            ).exclude(
                pk__in=deja
            ).order_by("first_name", "last_name")
        )

    return render(
        request,
        "projets/tache_detail.html",
        contexte
    )

@login_required
def tache_affectations(request, tache_id):
    """Affecter ou retirer des développeurs (US-17, US-18). Champs du formulaire : action, utilisateur."""
    tache = get_object_or_404(Tache.objects.select_related("projet"), pk=tache_id)
    exiger(peut_modifier_projet(request.user, tache.projet), "Seul le gestionnaire de ce projet peut affecter ses tâches.")

    if request.method == "POST":
        _traiter_affectation(request, tache)
        # Redirection après l'envoi : actualiser la page ne renvoie pas le formulaire une deuxième fois.
        # « next » : la fiche de la tâche affecte et retire aussi (maquette 28) et y revient.
        return _retour(request, defaut=reverse("tache_affectations", args=[tache.pk]))

    affectations = _affectations_actives(tache)
    disponibles = (
        Utilisateur.objects.filter(is_active=True, role__code_role=Role.Code.DEVELOPPEUR)
        .exclude(pk__in=[a.utilisateur_id for a in affectations])
        .order_by("last_name", "first_name")
    )
    contexte = {
        "tache": tache,
        "projet": tache.projet,
        "affectations": affectations,
        "developpeurs_disponibles": disponibles,
    }
    return render(request, "projets/tache_affectations.html", contexte)


def _traiter_affectation(request, tache):
    action = request.POST.get("action")
    identifiant = request.POST.get("utilisateur", "")
    if action not in ("affecter", "retirer") or not identifiant.isdigit():
        messages.error(request, "Demande invalide : choisissez un développeur et une action.")
        return
    developpeur = get_object_or_404(Utilisateur, pk=int(identifiant))

    try:
        if action == "affecter":
            services.affecter(acteur=request.user, tache=tache, developpeur=developpeur)
            messages.success(request, f"{_nom(developpeur)} est affecté à la tâche.")
        else:
            services.retirer(acteur=request.user, tache=tache, developpeur=developpeur)
            messages.success(request, f"{_nom(developpeur)} est retiré de la tâche. Ses heures déjà saisies sont conservées.")
    except ValidationError as erreur:
        messages.error(request, _texte(erreur))


# ---- Changement de statut ----


@login_required
@require_POST
def tache_statut(request, tache_id):
    """Changer le statut d'une tâche (US-15), depuis la fiche ou le Kanban. Champs : statut, next."""
    tache = get_object_or_404(Tache.objects.select_related("projet"), pk=tache_id)
    # Le droit est vérifié côté serveur : cacher le bouton dans le gabarit ne suffit pas à protéger la route.
    exiger(peut_modifier_projet(request.user, tache.projet), "Seul le gestionnaire de ce projet peut changer le statut de ses tâches.")

    try:
        services.changer_statut(acteur=request.user, tache=tache, nouveau_statut=request.POST.get("statut", ""))
    except ValidationError as erreur:
        messages.error(request, _texte(erreur))
    else:
        messages.success(request, f"Statut de « {tache.nom_tache} » : {tache.get_statut_tache_display()}.")
    return _retour(request, defaut=reverse("tache_detail", args=[tache.pk]))


# ---- Arborescence et Kanban ----


@login_required
def projet_arborescence(request, projet_id):
    """Tâches et sous-tâches du projet, avec les heures sans double comptage (US-11, US-28)."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_consulter_projet(request.user, projet), "L'arborescence d'un projet est réservée aux gestionnaires.")

    arbre, total_saisi = services.arbre_du_projet(projet)
    contexte = {
        "projet": projet,
        "peut_modifier": peut_modifier_projet(request.user, projet),
        "arbre": arbre,
        "total_saisi": total_saisi,
    }
    return render(request, "projets/arborescence.html", contexte)


@login_required
def projet_kanban(request, projet_id):
    """Tâches du projet en quatre colonnes par statut (US-25)."""
    projet = get_object_or_404(Projet, pk=projet_id)
    exiger(peut_consulter_projet(request.user, projet), "Le Kanban d'un projet est réservé aux gestionnaires.")

    taches = list(
        Tache.objects.filter(projet=projet)
        # Heures saisies et personnes affectées lues ici en deux requêtes, au lieu d'une par carte dans les filtres
        # du gabarit (projets/templatetags/projet_vues.py reprend tache.heures_saisies et les affectations préchargées).
        .annotate(
            heures_saisies=Coalesce(
                Sum("saisies_temps__heures_travaillees"), Value(Decimal("0")), output_field=DecimalField()
            )
        )
        .prefetch_related(Prefetch("affectations", queryset=Affectation.objects.select_related("utilisateur")))
        .order_by(F("date_echeance").asc(nulls_last=True), "nom_tache")
    )
    colonnes = [
        Colonne(code=statut.value, libelle=statut.label, taches=[t for t in taches if t.statut_tache == statut])
        for statut in ORDRE_KANBAN
    ]
    contexte = {
        "projet": projet,
        "peut_modifier": peut_modifier_projet(request.user, projet),
        "colonnes": colonnes,
    }
    return render(request, "projets/kanban.html", contexte)


# ---- Modifier une tâche (Sprint 5) ----


@login_required
def tache_modifier(request, tache_id):
    """Nom, description, estimation et échéance d'une tâche (US-13). Règles : services.modifier_tache (carte Y2)."""
    # Une tâche de modèle n'est pas une tâche de projet : page introuvable, comme pour les adresses des projets.
    tache = get_object_or_404(
        Tache.objects.select_related("projet", "tache_parente"), pk=tache_id, projet__est_template=False
    )
    exiger(peut_modifier_projet(request.user, tache.projet), "Seul le gestionnaire de ce projet peut modifier ses tâches.")
    if request.method == "POST":
        # Le formulaire travaille sur une copie : en cas d'erreur, l'en-tête garde le nom enregistré.
        form = TacheModifierForm(request.POST, instance=Tache.objects.get(pk=tache.pk))
        if form.is_valid():
            try:
                # Les champs du formulaire portent les noms des paramètres de modifier_tache (Y2).
                services.modifier_tache(acteur=request.user, tache=tache, **form.cleaned_data)
            except ValidationError as erreur:
                _reporter_erreurs(form, erreur)
            else:
                messages.success(request, f"Tâche « {form.cleaned_data['nom_tache']} » modifiée.")
                return redirect("tache_detail", tache_id=tache.pk)
    else:
        form = TacheModifierForm(instance=tache)

    # Même total que la fiche de la tâche : la tâche et ses sous-tâches, chaque saisie comptée une fois (Y1).
    racines, _ = services.arbre_du_projet(tache.projet)
    noeud, _ = _trouver(racines, tache.pk)
    contexte = {"projet": tache.projet, "tache": tache, "form": form, "heures_saisies": noeud.heures_saisies}
    return render(request, "projets/tache_modifier.html", contexte)
