from django import forms
from .models import Role, Utilisateur

class CreationCompteForm(forms.ModelForm):
    class Meta:
        model = Utilisateur
        fields = ["first_name", "last_name", "email", "role"]
        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Courriel",
            "role": "Rôle",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = Role.objects.filter(
            code_role__in=[
                Role.Code.EMPLOYE,
                Role.Code.GESTIONNAIRE,
            ]
        )