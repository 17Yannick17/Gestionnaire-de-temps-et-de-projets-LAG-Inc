
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from dataclasses import dataclass, field
from decimal import Decimal
from django.db.models import Sum

from temps.models import SaisieTemps
from .models import Projet, Tache, Affectation
from comptes.models import Role, Utilisateur
from .acces import est_admin, peut_modifier_projet


@transaction.atomic
def creer_tache(
    *,
    acteur,
    projet,
    nom_tache,
    description="",
    heures_estimees=0,
    date_echeance=None,
    parent=None,
    statut_tache=Tache.Statut.EN_ATTENTE
):
    """
    Crée une tâche ou une sous-tâche dans un projet.
    Statut initial : celui choisi par le gestionnaire, En attente par défaut (US-14).
    """

    # Vérifier les droits de l'utilisateur
    if (
        not acteur.is_authenticated
        or not acteur.is_active
        or not peut_modifier_projet(acteur, projet)
    ):
        raise PermissionDenied(
            "Vous n'avez pas le droit de créer "
            "une tâche dans ce projet."
        )

    # Construire la tâche
    tache = Tache(
        projet=projet,
        tache_parente=parent,
        nom_tache=nom_tache,
        description=description,
        heures_estimees=heures_estimees,
        date_echeance=date_echeance,
        statut_tache=statut_tache
    )

    # Vérifier les contraintes du modèle
    tache.full_clean()

    # Enregistrer dans la base de données
    tache.save()

    return tache


@transaction.atomic
def changer_statut(*, acteur, tache, nouveau_statut):
    """
    Modifie le statut d'une tâche.
    Seul le gestionnaire du projet ou l'administrateur
    peut effectuer cette opération.
    """

    # Vérifier les droits
    if (
        not acteur.is_authenticated
        or not acteur.is_active
        or not peut_modifier_projet(acteur, tache.projet)
    ):
        raise PermissionDenied(
            "Vous n'avez pas le droit de modifier cette tâche."
        )

    # Vérifier que le statut demandé est valide
    if nouveau_statut not in Tache.Statut.values:
        raise ValidationError({
            "statut_tache": "Le statut demandé est invalide."
        })

    # Modifier le statut
    tache.statut_tache = nouveau_statut

    # Vérifier les contraintes du modèle
    tache.full_clean()

    # Enregistrer uniquement le statut
    tache.save(update_fields=["statut_tache"])

    return tache


@transaction.atomic
def affecter(*, acteur, tache, developpeur):
    """
    Affecte un développeur à une tâche.
    """

    # Vérifier les droits du gestionnaire
    if (
        not acteur.is_authenticated
        or not acteur.is_active
        or not peut_modifier_projet(acteur, tache.projet)
    ):
        raise PermissionDenied(
            "Vous ne pouvez pas affecter de développeur "
            "à cette tâche."
        )

    # Une tâche terminée ne reçoit plus de nouvelle affectation (US-16 : on n'y saisit plus d'heures)
    if tache.statut_tache == Tache.Statut.TERMINEE:
        raise ValidationError(
            "Cette tâche est terminée : elle ne peut plus "
            "recevoir de nouvelle affectation."
        )

    # Vérifier le rôle et l'état du développeur
    if (
        not developpeur.is_active
        or developpeur.role.code_role != Role.Code.DEVELOPPEUR
    ):
        raise ValidationError(
            "L'utilisateur doit être un développeur actif."
        )

    # Créer l'affectation si elle n'existe pas
    affectation, creation = Affectation.objects.get_or_create(
        tache=tache,
        utilisateur=developpeur,
        defaults={"est_active": True}
    )

    # Réactiver une affectation précédemment retirée
    if not creation and not affectation.est_active:
        affectation.est_active = True
        affectation.save(update_fields=["est_active"])

    return affectation


@transaction.atomic
def retirer(*, acteur, tache, developpeur):
    """
    Retire un développeur d'une tâche sans supprimer
    l'historique de son affectation.
    """

    # Vérifier les droits du gestionnaire
    if (
        not acteur.is_authenticated
        or not acteur.is_active
        or not peut_modifier_projet(acteur, tache.projet)
    ):
        raise PermissionDenied(
            "Vous ne pouvez pas retirer de développeur "
            "de cette tâche."
        )

    # Rechercher l'affectation active
    affectation = Affectation.objects.filter(
        tache=tache,
        utilisateur=developpeur,
        est_active=True
    ).first()

    if affectation is None:
        raise ValidationError(
            "Ce développeur n'est pas affecté "
            "à cette tâche."
        )

    # Désactiver sans supprimer
    affectation.est_active = False
    affectation.save(update_fields=["est_active"])

    return affectation


@dataclass
class NoeudTache:
    """
    Représente une tâche dans l'arborescence.
    """
    tache: Tache
    niveau: int
    heures_estimees: Decimal
    heures_saisies: Decimal = Decimal("0")
    enfants: list = field(default_factory=list)


def arbre_du_projet(projet):
    """
    Construit l'arborescence des tâches d'un projet
    et calcule les heures sans double comptage.

    Retourne : (racines, total_saisi)
    """

    # Récupérer toutes les tâches du projet
    taches = list(
        Tache.objects.filter(projet=projet)
        .order_by("nom_tache", "pk")
    )

    # Calculer les heures directement saisies par tâche
    heures_directes = {
        ligne["tache_id"]: ligne["total"]
        for ligne in (
            SaisieTemps.objects
            .filter(tache__projet=projet)
            .values("tache_id")
            .annotate(total=Sum("heures_travaillees"))
        )
    }

    # Construire les noeuds
    noeuds = {}

    for tache in taches:
        noeuds[tache.pk] = NoeudTache(
            tache=tache,
            niveau=0,
            heures_estimees=tache.heures_estimees,
            heures_saisies=heures_directes.get(
                tache.pk, Decimal("0")
            )
        )

    # Relier les sous-tâches à leurs parents
    racines = []

    for tache in taches:
        noeud = noeuds[tache.pk]
        parent_id = tache.tache_parente_id

        if parent_id in noeuds:
            noeuds[parent_id].enfants.append(noeud)
        else:
            racines.append(noeud)

    # Cumuler les heures des sous-tâches
    visites = set()

    def totaliser(noeud, niveau, ancetres):
        identifiant = noeud.tache.pk

        if identifiant in ancetres:
            raise ValidationError(
                "Cycle détecté dans l'arborescence."
            )

        noeud.niveau = niveau
        visites.add(identifiant)

        for enfant in noeud.enfants:
            totaliser(
                enfant,
                niveau + 1,
                ancetres | {identifiant}
            )

            noeud.heures_saisies += (
                enfant.heures_saisies
            )

    for racine in racines:
        totaliser(racine, 0, set())

    if len(visites) != len(noeuds):
        raise ValidationError(
            "Hiérarchie des tâches invalide."
        )

    # Total global : chaque saisie est comptée une fois
    total_saisi = sum(
        heures_directes.values(),
        Decimal("0")
    )

    return racines, total_saisi

def _projet_y2(acteur, projet_id):
    """
    Relit les droits et verrouille le projet
    pendant l'opération.
    """

    if (
        not getattr(acteur, "is_authenticated", False)
        or acteur.pk is None
    ):
        raise PermissionDenied("Connexion obligatoire.")

    utilisateur = Utilisateur.objects.select_related("role").filter(
        pk=acteur.pk,
        is_active=True,
        statut_demande=Utilisateur.StatutDemande.APPROUVEE,
    ).first()

    if utilisateur is None:
        raise PermissionDenied(
            "Compte inactif ou non approuvé."
        )

    projet = Projet.objects.select_for_update().filter(
        pk=projet_id
    ).first()

    if projet is None or projet.est_template:
        raise ValidationError(
            "Ce projet n'existe pas ou est un modèle."
        )

    if not est_admin(utilisateur) and not (
        utilisateur.role.code_role == Role.Code.GESTIONNAIRE
        and projet.gestionnaire_id == utilisateur.pk
    ):
        raise PermissionDenied(
            "Vous ne pouvez pas modifier ce projet."
        )

    return utilisateur, projet


@transaction.atomic
def modifier_projet(
    *,
    acteur,
    projet,
    titre,
    description,
    date_debut,
    date_echeance,
    heures_estimees_totales,
    statut,
    gestionnaire=None
):
    """
    Modifie les informations et le statut d'un projet.
    US-05, US-06, US-66.

    Si gestionnaire=None, conserve le responsable actuel.
    """

    utilisateur, projet = _projet_y2(
        acteur, projet.pk
    )

    # Seul l'administrateur peut transférer un projet.
    if (
        gestionnaire is not None
        and gestionnaire.pk != projet.gestionnaire_id
    ):
        if not est_admin(utilisateur):
            raise PermissionDenied(
                "Seul l'administrateur peut changer "
                "le gestionnaire."
            )

        nouveau = Utilisateur.objects.filter(
            pk=gestionnaire.pk,
            is_active=True,
            role__code_role=Role.Code.GESTIONNAIRE,
            statut_demande=Utilisateur.StatutDemande.APPROUVEE,
        ).first()

        if nouveau is None:
            raise ValidationError({
                "gestionnaire":
                    "Choisissez un gestionnaire actif et approuvé."
            })

        projet.gestionnaire = nouveau

    # Modifier uniquement les champs autorisés.
    projet.titre = titre.strip()
    projet.description = description
    projet.date_debut = date_debut
    projet.date_echeance = date_echeance
    projet.heures_estimees_totales = heures_estimees_totales
    projet.statut = statut

    # Vérifier les contraintes du modèle.
    projet.full_clean()

    projet.save(update_fields=[
        "titre",
        "description",
        "date_debut",
        "date_echeance",
        "heures_estimees_totales",
        "statut",
        "gestionnaire",
    ])

    return projet


def projet_a_des_donnees(projet):
    """
    Vérifie si le projet possède des feuilles
    de temps ou des heures saisies.
    D10.
    """

    return (
        projet.feuilles_temps.exists()
        or SaisieTemps.objects.filter(
            tache__projet=projet
        ).exists()
    )


def motif_refus_suppression(*, projet):
    """
    Raison qui interdit de supprimer ce projet (écran 43), ou « » si c'est permis (écran 44). D10.
    Lecture seule : supprimer_projet revérifie au moment de l'envoi.
    """

    if projet_a_des_donnees(projet):
        return (
            "Ce projet possède des feuilles de temps ou "
            "des heures saisies : utilisez le statut Terminé."
        )

    return ""


@transaction.atomic
def supprimer_projet(*, acteur, projet):
    """
    Supprime un projet sans données de temps.
    US-07, US-65.
    """

    _, projet = _projet_y2(
        acteur, projet.pk
    )

    # Même texte que l'écran 43 (motif_refus_suppression).
    motif = motif_refus_suppression(projet=projet)

    if motif:
        raise ValidationError(motif)

    # Récupérer et verrouiller la hiérarchie des tâches.
    taches = dict(
        Tache.objects.select_for_update()
        .filter(projet=projet)
        .values_list("pk", "tache_parente_id")
    )

    try:
        # Supprimer les affectations en premier.
        Affectation.objects.filter(
            tache__projet=projet
        ).delete()

        # Supprimer les tâches de bas en haut.
        while taches:

            parents = set(taches.values())
            feuilles = set(taches) - parents

            if not feuilles:
                raise ValidationError(
                    "La hiérarchie des tâches contient un cycle."
                )

            Tache.objects.filter(
                pk__in=feuilles
            ).delete()

            for pk in feuilles:
                del taches[pk]

        # Supprimer le projet.
        projet.delete()

    except ProtectedError as exc:
        raise ValidationError(
            "Des données liées empêchent "
            "la suppression de ce projet."
        ) from exc


@transaction.atomic
def modifier_tache(
    *,
    acteur,
    tache,
    nom_tache,
    description,
    heures_estimees,
    date_echeance
):
    """
    Modifie les informations d'une tâche.
    US-13.

    Le projet, le parent et le statut restent inchangés.
    """

    # Relire le projet réel de la tâche.
    projet_id = Tache.objects.filter(
        pk=tache.pk
    ).values_list(
        "projet_id", flat=True
    ).first()

    _, projet = _projet_y2(
        acteur, projet_id
    )

    # Verrouiller la tâche.
    tache = Tache.objects.select_for_update().filter(
        pk=tache.pk,
        projet=projet
    ).first()

    if tache is None:
        raise ValidationError(
            "Cette tâche n'existe plus."
        )

    # Modifier uniquement les champs autorisés.
    tache.nom_tache = nom_tache.strip()
    tache.description = description
    tache.heures_estimees = heures_estimees
    tache.date_echeance = date_echeance

    # Vérifier les contraintes du modèle.
    tache.full_clean()

    tache.save(update_fields=[
        "nom_tache",
        "description",
        "heures_estimees",
        "date_echeance",
    ])

    return tache
