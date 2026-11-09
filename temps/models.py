
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from projets.models import Projet, Tache, Affectation


class FeuilleTemps(models.Model):

    class Statut(models.TextChoices):
        BROUILLON = "BROUILLON", "Brouillon"
        SOUMISE = "SOUMISE", "Soumise"
        APPROUVEE = "APPROUVEE", "Approuvée"
        REFUSEE = "REFUSEE", "Refusée"

    id_feuille = models.AutoField(primary_key=True)

    employe = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="feuilles_temps",
        db_column="id_employe"
    )

    projet = models.ForeignKey(
        Projet,
        on_delete=models.PROTECT,
        related_name="feuilles_temps",
        db_column="id_projet"
    )

    semaine_numero = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(53)
        ]
    )

    annee = models.PositiveSmallIntegerField()

    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.BROUILLON
    )

    approbateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="feuilles_validees",
        db_column="id_approbateur"
    )

    date_soumission = models.DateTimeField(
        null=True,
        blank=True
    )

    date_decision = models.DateTimeField(
        null=True,
        blank=True
    )

    commentaire_refus = models.TextField(
        blank=True
    )

    class Meta:
        db_table = "FEUILLE_TEMPS"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "employe",
                    "projet",
                    "annee",
                    "semaine_numero"
                ],
                name="unique_feuille_employe_projet_semaine"
            )
        ]

    def clean(self):
        erreurs = {}

        # Vérifier que la semaine existe dans l'année ISO
        if self.annee and self.semaine_numero:
            try:
                date.fromisocalendar(
                    self.annee,
                    self.semaine_numero,
                    1
                )
            except ValueError:
                erreurs["semaine_numero"] = (
                    "Numéro de semaine invalide pour cette année."
                )

        # Une décision doit identifier son responsable
        if self.statut in [
            self.Statut.APPROUVEE,
            self.Statut.REFUSEE
        ]:
            if not self.approbateur_id:
                erreurs["approbateur"] = (
                    "Un approbateur est obligatoire."
                )

            if not self.date_decision:
                erreurs["date_decision"] = (
                    "La date de décision est obligatoire."
                )

            # Vérifier le périmètre d'approbation
            if self.projet_id and self.approbateur_id:
                gestionnaire_id = self.projet.gestionnaire_id

                approbateur = self.approbateur

                est_admin = (
                    approbateur.is_superuser
                    or approbateur.role.code_role == "ADMIN"
                )

                if (
                    self.approbateur_id != gestionnaire_id
                    and not est_admin
                ):
                    erreurs["approbateur"] = (
                        "Cet utilisateur ne peut pas "
                        "valider les heures de ce projet."
                    )

        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):

        # Une feuille déjà approuvée est définitive
        if self.pk:
            deja_approuvee = type(self).objects.filter(
                pk=self.pk,
                statut=self.Statut.APPROUVEE
            ).exists()

            if deja_approuvee:
                raise ValidationError(
                    "Une feuille approuvée ne peut "
                    "plus être modifiée."
                )

        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.statut == self.Statut.APPROUVEE:
            raise ValidationError(
                "Une feuille approuvée ne peut pas "
                "être supprimée."
            )

        return super().delete(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.employe} - {self.projet} - "
            f"Semaine {self.semaine_numero}/{self.annee}"
        )


class SaisieTemps(models.Model):

    id_saisie = models.AutoField(primary_key=True)

    feuille = models.ForeignKey(
        FeuilleTemps,
        on_delete=models.PROTECT,
        related_name="saisies",
        db_column="id_feuille"
    )

    tache = models.ForeignKey(
        Tache,
        on_delete=models.PROTECT,
        related_name="saisies_temps",
        db_column="id_tache"
    )

    date_saisie = models.DateField()

    heures_travaillees = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ]
    )

    commentaire = models.CharField(
        max_length=255,
        blank=True
    )

    class Meta:
        db_table = "SAISIE_TEMPS"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    heures_travaillees__gt=0
                ),
                name="saisie_heures_positives"
            )
        ]

    def clean(self):
        erreurs = {}

        if not self.feuille_id or not self.tache_id:
            return

        feuille = self.feuille
        tache = self.tache

        # Vérifier si la feuille est modifiable
        if feuille.statut not in [
            FeuilleTemps.Statut.BROUILLON,
            FeuilleTemps.Statut.REFUSEE
        ]:
            erreurs["feuille"] = (
                "Cette feuille ne permet pas "
                "la saisie ou la modification d'heures."
            )

        # Empêcher la saisie sur une tâche terminée
        if tache.statut_tache == Tache.Statut.TERMINEE:
            erreurs["tache"] = (
                "Impossible de saisir des heures "
                "sur une tâche terminée."
            )

        # Vérifier que la tâche appartient au projet
        if tache.projet_id != feuille.projet_id:
            erreurs["tache"] = (
                "La tâche ne fait pas partie "
                "du projet de cette feuille."
            )

        # Vérifier la semaine de la date de travail
        if self.date_saisie:
            annee_iso, semaine_iso, _ = (
                self.date_saisie.isocalendar()
            )

            if (
                annee_iso != feuille.annee
                or semaine_iso != feuille.semaine_numero
            ):
                erreurs["date_saisie"] = (
                    "La date ne correspond pas "
                    "à la semaine de la feuille."
                )

        # Vérifier l'affectation de l'employé
        affectation_valide = Affectation.objects.filter(
            tache_id=self.tache_id,
            utilisateur_id=feuille.employe_id,
            est_active=True
        ).exists()

        if not affectation_valide:
            erreurs["tache"] = (
                "Cet employé n'est pas actuellement "
                "affecté à cette tâche."
            )

        # Empêcher la modification d'une saisie
        # liée précédemment à une feuille verrouillée
        if self.pk:
            ancienne_saisie = type(self).objects.filter(
                pk=self.pk
            ).select_related("feuille").first()

            if ancienne_saisie:
                if ancienne_saisie.feuille.statut in [
                    FeuilleTemps.Statut.SOUMISE,
                    FeuilleTemps.Statut.APPROUVEE
                ]:
                    erreurs["feuille"] = (
                        "Cette saisie appartient à "
                        "une feuille non modifiable."
                    )

        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.feuille.statut not in [
            FeuilleTemps.Statut.BROUILLON,
            FeuilleTemps.Statut.REFUSEE
        ]:
            raise ValidationError(
                "Impossible de supprimer une saisie "
                "d'une feuille soumise ou approuvée."
            )

        return super().delete(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.tache.nom_tache} - "
            f"{self.heures_travaillees} h - "
            f"{self.date_saisie}"
        )