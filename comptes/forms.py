from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Utilisateur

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


class CompteForm(forms.ModelForm):
    """Écran 19 · Modifier un compte (US-54) : prénom, nom et courriel. Le rôle se change dans la liste."""

    class Meta:
        model = Utilisateur
        fields = ["first_name", "last_name", "email"]
        error_messages = {
            "first_name": {"required": "Indiquez le prénom."},
            "last_name": {"required": "Indiquez le nom."},
            "email": {
                "required": "Indiquez le courriel.",
                "invalid": "Entrez une adresse courriel valide.",
                "unique": "Ce courriel est déjà utilisé par un autre compte.",
            },
        }
