
from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from comptes.models import Role
from projets.models import Affectation
from .models import FeuilleTemps


@transaction.atomic
def feuille_de_la_semaine(
    *,
    employe,
    projet,
    annee,
    semaine,
    creer=True
):
    """
    Récupère ou crée la feuille de temps d'un employé
    pour un projet et une semaine ISO.

    Si creer=False, retourne None lorsqu'aucune
    feuille n'existe.
    """

    # Vérifier que l'employé est un développeur actif
    if (
        not employe.is_authenticated
        or not employe.is_active
        or employe.role.code_role != Role.Code.DEVELOPPEUR
    ):
        raise PermissionDenied(
            "Seul un développeur actif peut "
            "accéder à ses feuilles de temps."
        )

    # Vérifier la validité de la semaine ISO
    try:
        date.fromisocalendar(annee, semaine, 1)
    except (TypeError, ValueError):
        raise ValidationError(
            "Le numéro de semaine ou l'année est invalide."
        )

    # Rechercher une feuille existante
    feuille = FeuilleTemps.objects.filter(
        employe=employe,
        projet=projet,
        annee=annee,
        semaine_numero=semaine
    ).first()

    if feuille is not None:
        return feuille

    # Ne pas créer si l'option creer=False
    if not creer:
        return None

    # Vérifier une affectation active dans ce projet
    est_affecte = Affectation.objects.filter(
        utilisateur=employe,
        tache__projet=projet,
        est_active=True
    ).exists()

    if not est_affecte:
        raise PermissionDenied(
            "Ce développeur n'a aucune affectation "
            "active dans ce projet."
        )

    # Créer la feuille uniquement si elle n'existe pas
    feuille, _ = FeuilleTemps.objects.get_or_create(
        employe=employe,
        projet=projet,
        annee=annee,
        semaine_numero=semaine,
        defaults={
            "statut": FeuilleTemps.Statut.BROUILLON
        }
    )

    return feuille
