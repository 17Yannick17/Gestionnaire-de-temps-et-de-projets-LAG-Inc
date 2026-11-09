
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


class Projet(models.Model):

    class Statut(models.TextChoices):
        ACTIF = "ACTIF", "Actif"
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        TERMINE = "TERMINE", "Terminé"

    id_projet = models.AutoField(primary_key=True)

    code_projet = models.CharField(
        max_length=20,
        unique=True
    )

    titre = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    gestionnaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="projets_geres",
        db_column="id_gestionnaire"
    )

    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.ACTIF
    )

    est_template = models.BooleanField(default=False)

    heures_estimees_totales = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    date_debut = models.DateField(
        null=True,
        blank=True
    )

    date_echeance = models.DateField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "PROJET"

    def clean(self):
        if (
            self.date_debut
            and self.date_echeance
            and self.date_echeance < self.date_debut
        ):
            raise ValidationError({
                "date_echeance":
                    "La date d'échéance ne peut pas "
                    "précéder la date de début."
            })

    def __str__(self):
        return f"{self.code_projet} - {self.titre}"


class Tache(models.Model):

    class Statut(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        EN_REVISION = "EN_REVISION", "En révision"
        TERMINEE = "TERMINEE", "Terminée"

    id_tache = models.AutoField(primary_key=True)

    projet = models.ForeignKey(
        Projet,
        on_delete=models.PROTECT,
        related_name="taches",
        db_column="id_projet"
    )

    tache_parente = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sous_taches",
        db_column="id_tache_parente"
    )

    nom_tache = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    statut_tache = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.EN_ATTENTE
    )

    heures_estimees = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    date_echeance = models.DateField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "TACHE"

    def clean(self):
        if self.tache_parente_id is None:
            return

        if self.pk is not None and self.tache_parente_id == self.pk:
            raise ValidationError({
                "tache_parente":
                    "Une tâche ne peut pas être son propre parent."
            })

        parent = self.tache_parente

        if self.projet_id and parent.projet_id != self.projet_id:
            raise ValidationError({
                "tache_parente":
                    "La tâche parente doit appartenir au même projet."
            })

        # Empêcher les cycles dans la hiérarchie
        identifiants_visites = set()

        while parent is not None:
            if parent.pk in identifiants_visites:
                raise ValidationError({
                    "tache_parente":
                        "La hiérarchie contient un cycle."
                })

            identifiants_visites.add(parent.pk)

            if self.pk is not None and parent.pk == self.pk:
                raise ValidationError({
                    "tache_parente":
                        "Une tâche ne peut pas être placée "
                        "sous l'un de ses descendants."
                })

            parent = parent.tache_parente

    def __str__(self):
        return self.nom_tache


class Affectation(models.Model):

    id_affectation = models.AutoField(primary_key=True)

    tache = models.ForeignKey(
        Tache,
        on_delete=models.PROTECT,
        related_name="affectations",
        db_column="id_tache"
    )

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="affectations",
        db_column="id_utilisateur"
    )

    est_active = models.BooleanField(default=True)

    date_affectation = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = "AFFECTATION"

        constraints = [
            models.UniqueConstraint(
                fields=["tache", "utilisateur"],
                name="unique_affectation_tache_utilisateur"
            )
        ]

    def __str__(self):
        return (
            f"{self.utilisateur} - "
            f"{self.tache.nom_tache}"
        )
