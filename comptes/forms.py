"""Formulaires de l'application comptes."""

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import UserCreationForm

from .models import Role, Utilisateur

class InscriptionForm(UserCreationForm):

    class Meta:
        model = Utilisateur

        fields = [
            "first_name",
            "last_name",
            "email",
        ]

        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Courriel",
        }

    def clean_email(self):
        courriel = self.cleaned_data["email"].strip().lower()

        if Utilisateur.objects.filter(email__iexact=courriel).exists():
            raise forms.ValidationError(
                "Ce courriel est déjà utilisé par un autre compte."
            )

        return courriel

class CreationCompteForm(forms.ModelForm):
    """
    Création d'un compte par l'administrateur (carte J3).

    US-50 : prénom, nom, courriel et rôle.
    US-51 : un courriel déjà utilisé est refusé avec un message clair.
    US-63 : à la création, seuls les rôles Gestionnaire et Développeur sont proposés
    (Sprint 3 : le code des développeurs s'affiche « Développeur »).
    Mot de passe initial : choisi par l'administrateur, confirmé et enregistré
    uniquement sous forme hachée. Il n'est jamais affiché après sa saisie.
    """

    ROLES_PERMIS = [
        (Role.Code.DEVELOPPEUR, "Développeur"),
        (Role.Code.GESTIONNAIRE, "Gestionnaire"),
    ]

    DESCRIPTIONS_ROLES = {
        Role.Code.DEVELOPPEUR: "Développeur",
        Role.Code.GESTIONNAIRE: "Gestionnaire de projet",
    }

    role = forms.ChoiceField(
        label="Rôle",
        choices=ROLES_PERMIS,
        initial=Role.Code.DEVELOPPEUR,
        error_messages={
            "required": "Choisissez un rôle.",
            "invalid_choice": "Choisissez Gestionnaire ou Développeur.",
        },
    )

    password1 = forms.CharField(
        label="Mot de passe initial",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        error_messages={"required": "Indiquez un mot de passe initial."},
    )

    password2 = forms.CharField(
        label="Confirmer le mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        error_messages={"required": "Confirmez le mot de passe."},
    )

    class Meta:
        model = Utilisateur
        fields = ["first_name", "last_name", "email"]
        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Courriel",
        }
        error_messages = {
            "first_name": {"required": "Indiquez le prénom."},
            "last_name": {"required": "Indiquez le nom."},
            "email": {
                "required": "Indiquez le courriel.",
                "invalid": "Indiquez un courriel valide, par exemple prenom.nom@lag.example.",
                "unique": "Ce courriel est déjà utilisé par un autre compte. Choisissez-en un autre.",
            },
        }

    def clean_first_name(self):
        return self.cleaned_data["first_name"].strip()

    def clean_last_name(self):
        return self.cleaned_data["last_name"].strip()

    def clean_email(self):
        courriel = self.cleaned_data["email"].strip().lower()
        if Utilisateur.objects.filter(email__iexact=courriel).exists():
            raise forms.ValidationError(
                "Ce courriel est déjà utilisé par un autre compte. Choisissez-en un autre.",
                code="unique",
            )
        return courriel

    def clean(self):
        donnees = super().clean()
        password1 = donnees.get("password1")
        password2 = donnees.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Les mots de passe ne correspondent pas.")

        if password1:
            # Applique les validateurs définis dans AUTH_PASSWORD_VALIDATORS.
            utilisateur = Utilisateur(
                first_name=donnees.get("first_name", ""),
                last_name=donnees.get("last_name", ""),
                email=donnees.get("email", ""),
            )
            try:
                validate_password(password1, user=utilisateur)
            except ValidationError as erreur:
                self.add_error("password1", erreur)

        return donnees

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        code = self.cleaned_data["role"]
        utilisateur.role, _ = Role.objects.get_or_create(
            code_role=code,
            defaults={"description": self.DESCRIPTIONS_ROLES[code]},
        )
        # Ne jamais enregistrer le mot de passe en clair.
        utilisateur.set_password(self.cleaned_data["password1"])
        if commit:
            utilisateur.save()
        return utilisateur
