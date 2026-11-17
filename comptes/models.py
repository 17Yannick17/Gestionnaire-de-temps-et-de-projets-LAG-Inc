
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.base_user import BaseUserManager


class Role(models.Model):

    class Code(models.TextChoices):
        ADMIN = "ADMIN", "Administrateur"
        GESTIONNAIRE = "GESTIONNAIRE", "Gestionnaire"
        DEVELOPPEUR = "DEVELOPPEUR", "Developpeur"

    id_role = models.AutoField(primary_key=True)

    code_role = models.CharField(
        max_length=20,
        choices=Code.choices,
        unique=True
    )

    description = models.CharField(
        max_length=255,
        blank=True
    )

    class Meta:
        db_table = "ROLE"

    def __str__(self):
        return self.get_code_role_display()


class UtilisateurManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Le courriel est obligatoire.")

        if not extra_fields.get("role") and not extra_fields.get("role_id"):
            raise ValueError("Un rôle doit être attribué.")

        email = self.normalize_email(email)

        utilisateur = self.model(
            email=email,
            **extra_fields
        )

        utilisateur.set_password(password)
        utilisateur.save(using=self._db)

        return utilisateur

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields["is_staff"] is not True:
            raise ValueError("is_staff doit être True.")

        if extra_fields["is_superuser"] is not True:
            raise ValueError("is_superuser doit être True.")

        if not extra_fields.get("role") and not extra_fields.get("role_id"):
            role_admin, _ = Role.objects.db_manager(
                self._db
            ).get_or_create(
                code_role=Role.Code.ADMIN,
                defaults={"description": "Administrateur système"}
            )
            extra_fields["role"] = role_admin

        return self.create_user(
            email,
            password,
            **extra_fields
        )


class Utilisateur(AbstractUser):

    class StatutDemande(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        APPROUVEE = "APPROUVEE", "Approuvée"
        REFUSEE = "REFUSEE", "Refusée"

    statut_demande = models.CharField(
        max_length=12,
        choices=StatutDemande.choices,
        default=StatutDemande.APPROUVEE,
    )

    # La connexion se fait par courriel
    username = None

    id_utilisateur = models.AutoField(primary_key=True)

    first_name = models.CharField(
        max_length=50,
        db_column="prenom"
    )

    last_name = models.CharField(
        max_length=50,
        db_column="nom"
    )

    email = models.EmailField(
        max_length=100,
        unique=True,
        db_column="courriel"
    )

    password = models.CharField(
        max_length=128,
        db_column="mot_de_passe_hash"
    )

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="utilisateurs",
        db_column="id_role"
    )

    is_active = models.BooleanField(
        default=True,
        db_column="est_actif"
    )

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UtilisateurManager()

    class Meta:
        db_table = "UTILISATEUR"

    def __str__(self):
        return f"{self.first_name} {self.last_name}"
