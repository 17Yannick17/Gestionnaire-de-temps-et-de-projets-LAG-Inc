
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import Tache, Affectation
from comptes.models import Role
from .acces import peut_modifier_projet


@transaction.atomic
def creer_tache(
    *,
    acteur,
    projet,
    nom_tache,
    description="",
    heures_estimees=0,
    date_echeance=None,
    parent=None
):
    """
    Crée une tâche ou une sous-tâche dans un projet.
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
        statut_tache=Tache.Statut.EN_ATTENTE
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
