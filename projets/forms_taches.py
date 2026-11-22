"""
Formulaire de création d'une tâche ou d'une sous-tâche (carte A2, Sprint 4).

Champs du contrat des écrans (section « Nouvelle tâche ») : nom_tache, description, heures_estimees,
date_echeance et statut_tache.

Ne sont PAS des champs du formulaire : le projet et la tâche parente. La vue les prend dans l'adresse
(/projets/<id>/taches/creer/?parent=<id>) après avoir vérifié les droits : un envoi truqué ne peut donc pas
rattacher la tâche à un autre projet.

L'enregistrement passe par projets.services.creer_tache (carte Y1), qui revérifie les règles du modèle.
"""

from decimal import Decimal

from django import forms

from .models import Tache


class TacheForm(forms.ModelForm):
    class Meta:
        model = Tache
        fields = ["nom_tache", "description", "heures_estimees", "date_echeance", "statut_tache"]
        labels = {
            "nom_tache": "Nom de la tâche",
            "description": "Description",
            "heures_estimees": "Heures estimées",
            "date_echeance": "Échéance",
            "statut_tache": "Statut initial",
        }
        error_messages = {
            "nom_tache": {
                "required": "Indiquez le nom de la tâche.",
                "max_length": "Le nom de la tâche ne peut pas dépasser 100 caractères.",
            },
            "heures_estimees": {
                "invalid": "Entrez un nombre d'heures valide.",
                "min_value": "Les heures estimées ne peuvent pas être négatives.",
                "max_digits": "Entrez au plus 9999,99 heures.",
                "max_whole_digits": "Entrez au plus 9999,99 heures.",
                "max_decimal_places": "Entrez au plus deux décimales.",
            },
            "date_echeance": {"invalid": "Entrez une date valide."},
            "statut_tache": {"invalid_choice": "Choisissez un des quatre statuts."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Laissés vides, ces champs prennent la valeur proposée par l'écran : 0 h et « En attente » (US-14).
        self.fields["heures_estimees"].required = False
        self.fields["statut_tache"].required = False

    def clean_heures_estimees(self):
        heures = self.cleaned_data.get("heures_estimees")
        return Decimal("0") if heures is None else heures

    def clean_statut_tache(self):
        return self.cleaned_data.get("statut_tache") or Tache.Statut.EN_ATTENTE
