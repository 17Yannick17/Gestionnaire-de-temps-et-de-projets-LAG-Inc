
from datetime import date
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from comptes.models import Utilisateur
from projets.models import Tache
from .models import SaisieTemps
from django.utils import timezone
from .acces import peut_traiter_feuille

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


@transaction.atomic
def enregistrer_saisies(*, employe, annee, semaine, saisies):
    """
    Enregistre les heures d'un développeur pour une semaine.

    Chaque saisie contient :
    - tache : instance de Tache
    - date : objet date
    - heures : nombre ou chaîne de caractères
    - note : commentaire facultatif

    Une valeur vide pour heures supprime la saisie.
    """

    # 1. Vérifier que l'employé est un développeur actif
    if (
        not employe.is_authenticated
        or not employe.is_active
        or employe.role.code_role != Role.Code.DEVELOPPEUR
    ):
        raise PermissionDenied(
            "Seul un développeur actif peut saisir des heures."
        )

    # Vérifier la semaine ISO
    try:
        date.fromisocalendar(annee, semaine, 1)
    except (TypeError, ValueError):
        raise ValidationError("Semaine ISO invalide.")

    # Verrouiller l'employé pendant l'enregistrement
    # pour protéger le plafond journalier.
    Utilisateur.objects.select_for_update().get(pk=employe.pk)

    # 2. Préparer les modifications demandées
    modifications = {}

    for ligne in saisies:
        tache = ligne.get("tache")
        jour = ligne.get("date")
        valeur = ligne.get("heures")
        note = str(ligne.get("note") or "").strip()

        if not isinstance(tache, Tache) or tache.pk is None:
            raise ValidationError("Tâche invalide.")

        if type(jour) is not date:
            raise ValidationError("Date invalide.")

        if jour.isocalendar()[:2] != (annee, semaine):
            raise ValidationError(
                "La date ne correspond pas à la semaine."
            )

        if len(note) > 255:
            raise ValidationError(
                "Le commentaire ne peut pas dépasser 255 caractères."
            )

        # Une case vide signifie supprimer les heures
        if valeur is None or str(valeur).strip() == "":
            heures = None
        else:
            try:
                heures = Decimal(
                    str(valeur).strip().replace(",", ".")
                )
            except (InvalidOperation, ValueError):
                raise ValidationError(
                    "Le nombre d'heures est invalide."
                )

            if (
                not heures.is_finite()
                or heures <= 0
                or heures > 24
                or heures.as_tuple().exponent < -2
            ):
                raise ValidationError(
                    "Les heures doivent être supérieures à 0, "
                    "au plus égales à 24 et comporter "
                    "au maximum deux décimales."
                )

        cle = (tache.pk, jour)

        if cle in modifications:
            raise ValidationError(
                "Une tâche apparaît plusieurs fois le même jour."
            )

        modifications[cle] = (tache, jour, heures, note)

    if not modifications:
        return 0

    # 3. Récupérer les heures existantes
    jours = {jour for _, jour in modifications}

    existantes = list(
        SaisieTemps.objects.filter(
            feuille__employe=employe,
            date_saisie__in=jours
        ).select_related("feuille")
    )

    par_case = defaultdict(list)
    totaux_jours = defaultdict(lambda: Decimal("0"))

    for saisie in existantes:
        cle = (saisie.tache_id, saisie.date_saisie)
        par_case[cle].append(saisie)

        totaux_jours[saisie.date_saisie] += (
            saisie.heures_travaillees
        )

    # Charger les feuilles existantes
    feuilles = {
        feuille.projet_id: feuille
        for feuille in FeuilleTemps.objects.select_for_update().filter(
            employe=employe,
            annee=annee,
            semaine_numero=semaine
        )
    }

    # 4. Vérifier les modifications et recalculer les totaux
    operations = []

    for cle, (tache, jour, heures, note) in modifications.items():
        anciennes = par_case.get(cle, [])

        if heures is None and not anciennes:
            continue

        feuille = feuilles.get(tache.projet_id)

        if feuille is not None and feuille.statut not in [
            FeuilleTemps.Statut.BROUILLON,
            FeuilleTemps.Statut.REFUSEE
        ]:
            raise ValidationError(
                "Une feuille soumise ou approuvée "
                "ne peut pas être modifiée."
            )

        if heures is not None:
            if tache.statut_tache == Tache.Statut.TERMINEE:
                raise ValidationError(
                    "Impossible de saisir des heures "
                    "sur une tâche terminée."
                )

            est_affecte = Affectation.objects.filter(
                tache=tache,
                utilisateur=employe,
                est_active=True
            ).exists()

            if not est_affecte:
                raise PermissionDenied(
                    "Cette tâche ne vous est pas affectée."
                )

        # Retirer les anciennes heures du total
        anciennes_heures = sum(
            (s.heures_travaillees for s in anciennes),
            Decimal("0")
        )

        totaux_jours[jour] -= anciennes_heures

        # Ajouter les nouvelles heures
        if heures is not None:
            totaux_jours[jour] += heures

        operations.append(
            (tache, jour, heures, note, anciennes)
        )

    # 5. Vérifier les 24 heures par jour
    if any(
        total > Decimal("24")
        for total in totaux_jours.values()
    ):
        raise ValidationError(
            "Le total ne peut pas dépasser "
            "24 heures par jour, tous projets confondus."
        )

    # 6. Appliquer les modifications
    for tache, jour, heures, note, anciennes in operations:

        # Supprimer une saisie si la case est vide
        if heures is None:
            for saisie in anciennes:
                saisie.delete()
            continue

        # Récupérer ou créer la feuille correspondante
        feuille = feuilles.get(tache.projet_id)

        if feuille is None:
            feuille = feuille_de_la_semaine(
                employe=employe,
                projet=tache.projet,
                annee=annee,
                semaine=semaine
            )
            feuilles[tache.projet_id] = feuille

        if anciennes:
            # Modifier la saisie existante
            saisie = anciennes[0]
            saisie.heures_travaillees = heures
            saisie.commentaire = note
            saisie.save(
                update_fields=["heures_travaillees", "commentaire"]
            )

            # Nettoyer d'éventuels doublons historiques
            for doublon in anciennes[1:]:
                doublon.delete()

        else:
            # Créer une nouvelle saisie
            SaisieTemps.objects.create(
                feuille=feuille,
                tache=tache,
                date_saisie=jour,
                heures_travaillees=heures,
                commentaire=note
            )

    return len(operations)


@transaction.atomic
def soumettre_semaine(*, employe, annee, semaine):
    """
    Soumet toutes les feuilles modifiables
    d'un développeur pour une semaine ISO.
    """

    # Vérifier les droits du développeur
    if (
        not employe.is_authenticated
        or not employe.is_active
        or employe.role.code_role != Role.Code.DEVELOPPEUR
    ):
        raise PermissionDenied(
            "Seul un développeur actif peut soumettre ses feuilles."
        )

    # Vérifier la semaine
    try:
        date.fromisocalendar(annee, semaine, 1)
    except (TypeError, ValueError):
        raise ValidationError("Semaine ISO invalide.")

    # Récupérer les feuilles à soumettre
    feuilles = list(
        FeuilleTemps.objects.select_for_update()
        .filter(
            employe=employe,
            annee=annee,
            semaine_numero=semaine,
            statut__in=[
                FeuilleTemps.Statut.BROUILLON,
                FeuilleTemps.Statut.REFUSEE,
            ],
        )
        .order_by("projet_id")
    )

    if not feuilles:
        raise ValidationError(
            "Aucune feuille en brouillon ou refusée à soumettre."
        )

    maintenant = timezone.now()

    # Soumettre chaque feuille
    for feuille in feuilles:
        feuille.statut = FeuilleTemps.Statut.SOUMISE
        feuille.date_soumission = maintenant

        # Effacer les informations d'une ancienne décision
        feuille.approbateur = None
        feuille.date_decision = None
        feuille.commentaire_refus = ""

        feuille.save(
            update_fields=[
                "statut",
                "date_soumission",
                "approbateur",
                "date_decision",
                "commentaire_refus",
            ]
        )

    return feuilles


def _verifier_droit_decision(*, acteur, feuille):
    """
    Vérifie que l'utilisateur peut approuver
    ou refuser la feuille.
    """

    if (
        not acteur.is_authenticated
        or not acteur.is_active
        or not (
            acteur.is_superuser
            or acteur.role.code_role in [
                Role.Code.ADMIN,
                Role.Code.GESTIONNAIRE,
            ]
        )
        or not peut_traiter_feuille(acteur, feuille)
    ):
        raise PermissionDenied(
            "Vous ne pouvez pas traiter cette feuille de temps."
        )


@transaction.atomic
def approuver(*, acteur, feuille):
    """
    Approuve une feuille soumise.
    Une feuille approuvée devient définitive.
    """

    # Récupérer et verrouiller la feuille
    feuille = FeuilleTemps.objects.select_for_update().get(
        pk=feuille.pk
    )

    # Vérifier les autorisations
    _verifier_droit_decision(
        acteur=acteur,
        feuille=feuille
    )

    # Seules les feuilles soumises sont approuvables
    if feuille.statut != FeuilleTemps.Statut.SOUMISE:
        raise ValidationError(
            "Seule une feuille soumise peut être approuvée."
        )

    # Enregistrer la décision
    feuille.statut = FeuilleTemps.Statut.APPROUVEE
    feuille.approbateur = acteur
    feuille.date_decision = timezone.now()
    feuille.commentaire_refus = ""

    feuille.save(
        update_fields=[
            "statut",
            "approbateur",
            "date_decision",
            "commentaire_refus",
        ]
    )

    return feuille


@transaction.atomic
def refuser(*, acteur, feuille, motif):
    """
    Refuse une feuille soumise avec un motif.
    La feuille redevient modifiable.
    """

    # Récupérer et verrouiller la feuille
    feuille = FeuilleTemps.objects.select_for_update().get(
        pk=feuille.pk
    )

    # Vérifier les autorisations
    _verifier_droit_decision(
        acteur=acteur,
        feuille=feuille
    )

    # Seules les feuilles soumises sont refusables
    if feuille.statut != FeuilleTemps.Statut.SOUMISE:
        raise ValidationError(
            "Seule une feuille soumise peut être refusée."
        )

    # Vérifier le motif
    if not isinstance(motif, str) or not motif.strip():
        raise ValidationError(
            "Le motif du refus est obligatoire."
        )

    # Enregistrer le refus
    feuille.statut = FeuilleTemps.Statut.REFUSEE
    feuille.approbateur = acteur
    feuille.date_decision = timezone.now()
    feuille.commentaire_refus = motif.strip()

    feuille.save(
        update_fields=[
            "statut",
            "approbateur",
            "date_decision",
            "commentaire_refus",
        ]
    )

    return feuille

