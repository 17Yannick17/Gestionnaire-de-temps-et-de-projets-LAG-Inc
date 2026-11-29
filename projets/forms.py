from django import forms
from django.db.models import Q

from comptes.models import Role, Utilisateur

from .acces import est_admin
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


def champ_gestionnaire(actuel=None):
    """
    Liste « Gestionnaire responsable », réservée à l'administrateur (décisions D7 et D9) :
    les gestionnaires actifs et approuvés, plus le responsable actuel d'un projet modifié (le garder ne change rien).
    """
    personnes = Q(
        is_active=True,
        statut_demande=Utilisateur.StatutDemande.APPROUVEE,
        role__code_role=Role.Code.GESTIONNAIRE,
    )
    if actuel is not None:
        personnes |= Q(pk=actuel)
    return forms.ModelChoiceField(
        label="Gestionnaire responsable",
        queryset=Utilisateur.objects.filter(personnes).order_by("first_name", "last_name", "pk"),
        initial=actuel,
        error_messages={
            "required": "Choisissez le gestionnaire responsable.",
            "invalid_choice": "Choisissez un gestionnaire actif et approuvé.",
        },
    )


class ProjetCreerForm(ProjetForm):
    """
    Écran 25 · Nouveau projet avec sa section 4 « Modèle (facultatif) » (carte A3 du Sprint 5, US-22, US-23).

    Ajoute aux six champs de ProjetForm la liste « modele » et la case « enregistrer_modele ».
    Ce ne sont pas des champs du modèle Projet : la vue projet_creer s'en sert pour choisir la règle à appliquer.
    Pour l'administrateur seulement, la liste « gestionnaire » choisit le responsable du projet (carte A4, US-65, D7) ;
    pour un gestionnaire, le responsable est toujours lui-même.
    """

    modele = forms.ModelChoiceField(
        label="Modèle",
        queryset=Projet.objects.filter(est_template=True),
        required=False,
        error_messages={"invalid_choice": "Ce modèle n'existe plus. Choisissez-en un autre."},
    )
    enregistrer_modele = forms.BooleanField(label="Enregistrer aussi ce projet comme modèle", required=False)

    def __init__(self, *args, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)
        if utilisateur is not None and est_admin(utilisateur):
            self.fields["gestionnaire"] = champ_gestionnaire()


class ProjetModifierForm(forms.ModelForm):
    """
    Écran 42 · Modifier un projet (carte A3 du Sprint 5, US-05, US-06, US-66).

    Le code du projet n'est pas un champ : il ne peut pas être modifié (décision D9).
    Pour l'administrateur seulement, le champ « gestionnaire » permet de transférer le projet (D9).
    L'enregistrement passe par projets.services.modifier_projet (carte Y2), qui revérifie ces droits.
    """

    class Meta:
        model = Projet
        fields = ["titre", "description", "statut", "heures_estimees_totales", "date_debut", "date_echeance"]
        labels = {
            "titre": "Titre",
            "description": "Description",
            "statut": "État du projet",
            "heures_estimees_totales": "Budget d'heures",
            "date_debut": "Date de début",
            "date_echeance": "Échéance",
        }
        error_messages = {
            "titre": {
                "required": "Indiquez le titre du projet.",
                "max_length": "Le titre ne peut pas dépasser 100 caractères.",
            },
            "statut": {
                "required": "Choisissez l'état du projet.",
                "invalid_choice": "Choisissez un des trois états : Actif, En attente ou Terminé.",
            },
            "heures_estimees_totales": {
                **ProjetForm.Meta.error_messages["heures_estimees_totales"],
                "max_digits": "Entrez au plus 999999,99 heures.",
                "max_whole_digits": "Entrez au plus 999999,99 heures.",
                "max_decimal_places": "Entrez au plus deux décimales.",
            },
            "date_debut": {"invalid": "Entrez une date valide."},
            "date_echeance": {"invalid": "Entrez une date valide."},
        }

    def __init__(self, *args, utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        if est_admin(utilisateur):
            self.fields["gestionnaire"] = champ_gestionnaire(actuel=self.instance.gestionnaire_id)


class ModeleForm(forms.Form):
    """
    Enregistrer un projet comme modèle (carte A3 du Sprint 5, US-19) : code et nom du nouveau modèle.
    Le code est unique parmi les projets et les modèles : la règle est revérifiée par projets/modeles.py (carte Y3).
    """

    code_projet = forms.CharField(
        label="Code du modèle",
        max_length=20,
        error_messages={
            "required": "Indiquez le code du modèle.",
            "max_length": "Le code ne peut pas dépasser 20 caractères.",
        },
    )
    titre = forms.CharField(
        label="Nom du modèle",
        max_length=100,
        error_messages={
            "required": "Indiquez le nom du modèle.",
            "max_length": "Le nom ne peut pas dépasser 100 caractères.",
        },
    )
