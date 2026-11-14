from django import forms

from .models import Projet


class ProjetForm(forms.ModelForm):
    """
    Création d'un projet par un gestionnaire (carte A2).

    Champs du contrat C0, section 5 : code_projet, titre, description, date_debut,
    date_echeance et heures_estimees_totales.

    Ne sont PAS des champs du formulaire, pour qu'un envoi truqué ne puisse pas les imposer :
    le gestionnaire (fixé par la vue à l'utilisateur connecté), le statut (ACTIF par défaut)
    et est_template (False par défaut).

    La règle « l'échéance ne précède pas le début » est vérifiée par Projet.clean().
    """

    class Meta:
        model = Projet
        fields = [
            "code_projet",
            "titre",
            "description",
            "date_debut",
            "date_echeance",
            "heures_estimees_totales",
        ]
        labels = {
            "code_projet": "Code du projet",
            "titre": "Titre",
            "description": "Description",
            "date_debut": "Date de début",
            "date_echeance": "Échéance",
            "heures_estimees_totales": "Budget d'heures",
        }
        error_messages = {
            "code_projet": {
                "required": "Indiquez le code du projet.",
                "unique": "Ce code de projet est déjà utilisé. Choisissez-en un autre.",
            },
            "titre": {"required": "Indiquez le titre du projet."},
            "heures_estimees_totales": {
                "required": "Indiquez le budget d'heures.",
                "invalid": "Entrez un nombre d'heures valide.",
                "min_value": "Le budget d'heures ne peut pas être négatif.",
            },
        }

    def clean_code_projet(self):
        return self.cleaned_data["code_projet"].strip()

    def clean_titre(self):
        return self.cleaned_data["titre"].strip()
