
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from temps.models import FeuilleTemps
from .models import Role, Utilisateur


def _comptes_verrouilles(acteur, cible):
    """
    Relit et verrouille les comptes pendant la transaction.
    Vérifie également les droits de l'administrateur.
    """
    if (
        not getattr(acteur, "is_authenticated", False)
        or acteur.pk is None
    ):
        raise PermissionDenied(
            "Seul un administrateur actif peut gérer les comptes."
        )

    comptes = {
        compte.pk: compte
        for compte in Utilisateur.objects.select_for_update()
        .filter(pk__in=[acteur.pk, cible.pk])
        .order_by("pk")
    }

    admin = comptes.get(acteur.pk)
    compte = comptes.get(cible.pk)

    if (
        admin is None
        or not admin.is_active
        or admin.role.code_role != Role.Code.ADMIN
        or admin.statut_demande
        != Utilisateur.StatutDemande.APPROUVEE
    ):
        raise PermissionDenied(
            "Seul un administrateur actif peut gérer les comptes."
        )

    if (
        compte is None
        or compte.statut_demande
        != Utilisateur.StatutDemande.APPROUVEE
    ):
        raise ValidationError(
            "Ce compte n'est pas approuvé ou n'existe plus."
        )

    return admin, compte


def _proteger_admin(acteur, cible):
    """
    Empêche les opérations interdites sur les administrateurs.
    """

    if acteur.pk == cible.pk:
        raise ValidationError(
            "Vous ne pouvez pas effectuer cette action "
            "sur votre propre compte."
        )

    if (
        cible.is_active
        and cible.role.code_role == Role.Code.ADMIN
    ):
        autre_admin = Utilisateur.objects.filter(
            role__code_role=Role.Code.ADMIN,
            is_active=True,
            statut_demande=Utilisateur.StatutDemande.APPROUVEE,
        ).exclude(pk=cible.pk).exists()

        if not autre_admin:
            raise ValidationError(
                "Il doit rester au moins un administrateur actif."
            )


def _fermer_sessions(cible):
    """
    Supprime les sessions Django du compte.
    """

    sessions = Session.objects.filter(
        expire_date__gt=timezone.now()
    )

    for session in sessions.iterator():
        identifiant = session.get_decoded().get(SESSION_KEY)

        if str(identifiant) == str(cible.pk):
            session.delete()


def compte_a_des_donnees(cible):
    """
    Vérifie si un compte possède des données métier liées.
    """

    return (
        cible.projets_geres.exists()
        or cible.affectations.exists()
        or cible.feuilles_temps.exists()
        or cible.feuilles_validees.exists()
    )


@transaction.atomic
def modifier_compte(
    *,
    acteur,
    cible,
    first_name,
    last_name,
    email
):
    """
    Modifie le prénom, le nom et le courriel d'un compte.
    US-54 - D8.
    """

    _, compte = _comptes_verrouilles(acteur, cible)

    compte.first_name = first_name.strip()
    compte.last_name = last_name.strip()
    compte.email = email.strip().lower()

    courriel_existant = Utilisateur.objects.filter(
        email__iexact=compte.email
    ).exclude(pk=compte.pk).exists()

    if courriel_existant:
        raise ValidationError({
            "email": "Ce courriel est déjà utilisé par un autre compte."
        })

    compte.full_clean(exclude=["password"])

    try:
        with transaction.atomic():
            compte.save(update_fields=[
                "first_name",
                "last_name",
                "email",
            ])

    except IntegrityError as exc:
        raise ValidationError({
            "email": "Ce courriel est déjà utilisé par un autre compte."
        }) from exc

    return compte


@transaction.atomic
def changer_role(*, acteur, cible, nouveau_role):
    """
    Change le rôle d'un compte.
    US-64 - D3.
    """

    admin, compte = _comptes_verrouilles(acteur, cible)

    _proteger_admin(admin, compte)

    if nouveau_role not in Role.Code.values:
        raise ValidationError(
            "Veuillez choisir un rôle valide."
        )

    role = Role.objects.filter(
        code_role=nouveau_role
    ).first()

    if role is None:
        raise ValidationError(
            "Le rôle demandé n'existe pas dans la base."
        )

    if compte.role_id == role.pk:
        return compte

    # Seuls les vrais projets se transfèrent : un modèle créé par ce compte ne bloque pas (carte A4).
    if compte.projets_geres.filter(est_template=False).exists():
        raise ValidationError(
            "Transférez d'abord les projets gérés par ce compte."
        )

    if (
        compte.role.code_role == Role.Code.DEVELOPPEUR
        and compte.feuilles_temps.exclude(
            statut=FeuilleTemps.Statut.APPROUVEE
        ).exists()
    ):
        raise ValidationError(
            "Ce développeur possède une feuille "
            "de temps non approuvée."
        )

    compte.role = role

    # Ne pas conserver les privilèges Django
    # après avoir quitté le rôle Administrateur.
    if nouveau_role != Role.Code.ADMIN:
        compte.is_staff = False
        compte.is_superuser = False

    compte.save(update_fields=[
        "role",
        "is_staff",
        "is_superuser",
    ])

    return compte


@transaction.atomic
def changer_activation(*, acteur, cible, actif):
    """
    Active ou désactive un compte sans supprimer ses données.
    US-55, US-56 - D4.
    """

    admin, compte = _comptes_verrouilles(acteur, cible)

    _proteger_admin(admin, compte)

    if not isinstance(actif, bool):
        raise ValidationError(
            "Le statut d'activation doit être un booléen."
        )

    # Un gestionnaire responsable de projets les transfère d'abord (même règle que changer_role, écran 22).
    if not actif and compte.projets_geres.filter(est_template=False).exists():
        raise ValidationError(
            "Transférez d'abord les projets gérés par ce compte."
        )

    compte.is_active = actif

    compte.save(update_fields=["is_active"])

    if not actif:
        _fermer_sessions(compte)

    return compte


@transaction.atomic
def reinitialiser_mot_de_passe(
    *,
    acteur,
    cible,
    mot_de_passe
):
    """
    Réinitialise le mot de passe d'un compte.
    US-57 - D2.
    """

    _, compte = _comptes_verrouilles(acteur, cible)

    # Appliquer les règles de validation de Django.
    validate_password(
        mot_de_passe,
        user=compte
    )

    # Enregistrer uniquement le mot de passe haché.
    compte.set_password(mot_de_passe)

    compte.save(update_fields=["password"])

    _fermer_sessions(compte)

    return compte


@transaction.atomic
def supprimer_compte(*, acteur, cible):
    """
    Supprime un compte uniquement s'il ne possède
    aucune donnée métier liée.
    US-58 - D5.
    """

    admin, compte = _comptes_verrouilles(acteur, cible)

    _proteger_admin(admin, compte)

    message = (
        "Ce compte a des données : désactivez-le plutôt."
    )

    if compte_a_des_donnees(compte):
        raise ValidationError(message)

    _fermer_sessions(compte)

    try:
        compte.delete()

    except ProtectedError as exc:
        raise ValidationError(message) from exc


@transaction.atomic
def preparer_reinitialisation(*, acteur, cible):
    """
    Réinitialisation par lien (US-57, décision D2 revue) : l'ancien mot de passe devient inutilisable
    et les sessions du compte sont fermées. La personne choisit ensuite son nouveau mot de passe par le lien
    que l'administrateur lui transmet. La vue crée le jeton du lien APRÈS cet appel : il dépend du hachage enregistré.
    """

    _, compte = _comptes_verrouilles(acteur, cible)

    compte.set_unusable_password()
    compte.save(update_fields=["password"])

    _fermer_sessions(compte)

    return compte


def motif_refus_suppression(*, acteur, cible):
    """
    Raison qui interdit de supprimer ce compte (écran 22), ou « » si la suppression est permise.
    Lecture seule : supprimer_compte revérifie tout au moment de l'envoi.
    """

    try:
        _proteger_admin(acteur, cible)
    except ValidationError as erreur:
        return " ".join(erreur.messages)

    if compte_a_des_donnees(cible):
        return "Ce compte a des données : désactivez-le plutôt."

    return ""


def motif_refus_desactivation(*, acteur, cible):
    """
    Raison qui interdit de désactiver ce compte, ou « » si c'est permis (bouton « Désactiver » de l'écran 22).
    Lecture seule : changer_activation revérifie tout au moment de l'envoi.
    """

    try:
        _proteger_admin(acteur, cible)
    except ValidationError as erreur:
        return " ".join(erreur.messages)

    if cible.projets_geres.filter(est_template=False).exists():
        return "Transférez d'abord les projets gérés par ce compte."

    return ""
