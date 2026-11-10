"""Formulaires de l'application comptes."""

import secrets

from django import forms

from .models import Role, Utilisateur


class CreationCompteForm(forms.ModelForm):
    """
    Création d'un compte par l'administrateur (carte J3).

    US-50 : prénom, nom, courriel et rôle.
    US-51 : un courriel déjà utilisé est refusé avec un message clair.
    US-63 : à la création, seuls les rôles Gestionnaire et Employé sont proposés.
    ENF-SEC-01 : le mot de passe initial est généré puis seulement haché ; il n'est jamais affiché.
    """

    ROLES_PERMIS = [
        (Role.Code.EMPLOYE, "Employé"),
        (Role.Code.GESTIONNAIRE, "Gestionnaire"),
    ]

    DESCRIPTIONS_ROLES = {
        Role.Code.EMPLOYE: "Employé",
        Role.Code.GESTIONNAIRE: "Gestionnaire de projet",
    }

    role = forms.ChoiceField(
        label="Rôle",
        choices=ROLES_PERMIS,
        initial=Role.Code.EMPLOYE,
        error_messages={
            "required": "Choisissez un rôle.",
            "invalid_choice": "Choisissez Gestionnaire ou Employé.",
        },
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
        # Vérification explicite, insensible à la casse (US-51, ENF-INT-01).
        if Utilisateur.objects.filter(email__iexact=courriel).exists():
            raise forms.ValidationError(
                "Ce courriel est déjà utilisé par un autre compte. Choisissez-en un autre.",
                code="unique",
            )
        return courriel

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        code = self.cleaned_data["role"]
        utilisateur.role, _ = Role.objects.get_or_create(
            code_role=code,
            defaults={"description": self.DESCRIPTIONS_ROLES[code]},
        )
        # Mot de passe initial généré au hasard : seul son hachage est enregistré,
        # il n'est ni affiché ni conservé en clair (ENF-SEC-01).
        utilisateur.set_password(secrets.token_urlsafe(24))
        if commit:
            utilisateur.save()
        return utilisateur
