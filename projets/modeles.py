
"""Règles métier des modèles de projets (Sprint 5, Y3)."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from comptes.models import Role, Utilisateur
from .acces import (
    est_admin,
    peut_gerer_modeles,
    peut_modifier_projet,
    peut_supprimer_modele,
)
from .models import Projet, Tache


def _acteur_autorise(acteur):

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

    if utilisateur is None or not peut_gerer_modeles(utilisateur):
        raise PermissionDenied(
            "Les modèles sont réservés aux gestionnaires "
            "et à l'administrateur."
        )

    return utilisateur


def _source(objet, *, est_template):

    source = Projet.objects.select_for_update().filter(
        pk=objet.pk,
        est_template=est_template,
    ).first()

    if source is None:
        raise ValidationError(
            "Le projet ou le modèle demandé est introuvable."
        )

    return source


def _creer_projet(**champs):

    projet = Projet(**champs)

    projet.code_projet = projet.code_projet.strip()
    projet.titre = projet.titre.strip()

    if Projet.objects.filter(
        code_projet__iexact=projet.code_projet
    ).exists():

        raise ValidationError({
            "code_projet": "Ce code est déjà utilisé."
        })

    projet.full_clean()

    try:
        projet.save(force_insert=True)

    except IntegrityError as exc:
        raise ValidationError(
            "Impossible de créer le projet ou le modèle : "
            "vérifiez notamment l'unicité du code."
        ) from exc

    return projet


def _copier_taches(source, destination):
    """
    Copie les parents avant leurs enfants
    et remplace les identifiants.
    """

    restantes = list(
        Tache.objects.select_for_update()
        .filter(projet=source)
        .order_by("pk")
    )

    copies = {}

    while restantes:

        suivantes = []

        for originale in restantes:

            parent_id = originale.tache_parente_id

            if parent_id is not None and parent_id not in copies:

                suivantes.append(originale)
                continue

            copie = Tache(
                projet=destination,
                tache_parente=copies.get(parent_id),
                nom_tache=originale.nom_tache,
                description=originale.description,
                heures_estimees=originale.heures_estimees,
                statut_tache=Tache.Statut.EN_ATTENTE,
                date_echeance=None,
            )

            copie.full_clean()
            copie.save()

            copies[originale.pk] = copie

        if len(suivantes) == len(restantes):

            raise ValidationError(
                "La hiérarchie contient un cycle "
                "ou un parent extérieur au projet."
            )

        restantes = suivantes


@transaction.atomic
def enregistrer_comme_modele(
    *,
    acteur,
    projet,
    code_projet,
    titre
):
    """
    US-19 : copie un projet sans ses données d'exécution.
    """

    utilisateur = _acteur_autorise(acteur)

    source = _source(
        projet,
        est_template=False,
    )

    if not peut_modifier_projet(utilisateur, source):

        raise PermissionDenied(
            "Seul le gestionnaire du projet ou "
            "l'administrateur peut créer son modèle."
        )

    modele = _creer_projet(
        code_projet=code_projet,
        titre=titre,
        description=source.description,
        gestionnaire=utilisateur,
        est_template=True,
        statut=Projet.Statut.EN_ATTENTE,
        heures_estimees_totales=source.heures_estimees_totales,
        date_debut=None,
        date_echeance=None,
    )

    _copier_taches(source, modele)

    return modele


@transaction.atomic
def creer_projet_depuis_modele(
    *,
    acteur,
    modele,
    code_projet,
    titre=None,
    description=None,
    heures_estimees_totales=None,
    date_debut=None,
    date_echeance=None,
    gestionnaire=None,
):
    """
    US-22 et US-23 : crée un projet indépendant
    depuis un modèle partagé.
    """

    utilisateur = _acteur_autorise(acteur)

    source = _source(
        modele,
        est_template=True,
    )

    # Déterminer le gestionnaire du nouveau projet.

    if est_admin(utilisateur):

        if gestionnaire is None:

            raise ValidationError({
                "gestionnaire": "Choisissez un gestionnaire."
            })

        responsable = Utilisateur.objects.filter(
            pk=gestionnaire.pk,
            role__code_role=Role.Code.GESTIONNAIRE,
            is_active=True,
            statut_demande=Utilisateur.StatutDemande.APPROUVEE,
        ).first()

        if responsable is None:

            raise ValidationError({
                "gestionnaire":
                    "Choisissez un gestionnaire actif et approuvé."
            })

    else:

        if (
            gestionnaire is not None
            and gestionnaire.pk != utilisateur.pk
        ):

            raise PermissionDenied(
                "Seul l'administrateur peut choisir "
                "un autre gestionnaire."
            )

        responsable = utilisateur

    projet = _creer_projet(
        code_projet=code_projet,

        titre=(
            source.titre
            if titre is None
            else titre
        ),

        description=(
            source.description
            if description is None
            else description
        ),

        heures_estimees_totales=(
            source.heures_estimees_totales
            if heures_estimees_totales is None
            else heures_estimees_totales
        ),

        gestionnaire=responsable,
        est_template=False,
        statut=Projet.Statut.ACTIF,
        date_debut=date_debut,
        date_echeance=date_echeance,
    )

    _copier_taches(source, projet)

    return projet


@transaction.atomic
def supprimer_modele(
    *,
    acteur,
    modele,
    code_confirmation
):
    """
    US-24 : seul le créateur ou l'administrateur
    peut supprimer le modèle.
    """

    utilisateur = _acteur_autorise(acteur)

    source = _source(
        modele,
        est_template=True,
    )

    if not peut_supprimer_modele(utilisateur, source):

        raise PermissionDenied(
            "Seul le créateur du modèle ou "
            "l'administrateur peut le supprimer."
        )

    if code_confirmation != source.code_projet:

        raise ValidationError(
            "Le code saisi ne correspond pas "
            "au code du modèle."
        )

    taches = dict(
        Tache.objects.select_for_update()
        .filter(projet=source)
        .values_list("pk", "tache_parente_id")
    )

    try:

        # Supprimer les enfants avant leurs parents.

        while taches:

            feuilles = set(taches) - set(taches.values())

            if not feuilles:

                raise ValidationError(
                    "La hiérarchie du modèle contient un cycle."
                )

            Tache.objects.filter(
                pk__in=feuilles
            ).delete()

            for pk in feuilles:
                del taches[pk]

        source.delete()

    except ProtectedError as exc:

        raise ValidationError(
            "Des données liées empêchent "
            "la suppression de ce modèle."
        ) from exc
