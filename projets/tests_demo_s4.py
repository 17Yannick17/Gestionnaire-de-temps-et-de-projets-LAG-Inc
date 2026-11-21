
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from comptes.models import Role, Utilisateur
from projets.models import Projet, Tache, Affectation
from temps.models import SaisieTemps


class CommandeDemoTests(TestCase):

    def test_commande_rejouable(self):

        role_g, _ = Role.objects.get_or_create(
            code_role=Role.Code.GESTIONNAIRE
        )

        role_d, _ = Role.objects.get_or_create(
            code_role=Role.Code.DEVELOPPEUR
        )

        Utilisateur.objects.create_user(
            email="gestionnaire-demo@test.com",
            password="MotDePasseTest123!",
            first_name="Gestionnaire",
            last_name="Test",
            role=role_g
        )

        Utilisateur.objects.create_user(
            email="developpeur-demo@test.com",
            password="MotDePasseTest123!",
            first_name="Développeur",
            last_name="Test",
            role=role_d
        )

        sortie = StringIO()

        # Première exécution
        call_command("peupler_demo_s4", stdout=sortie)

        # Deuxième exécution
        call_command("peupler_demo_s4", stdout=sortie)

        projet = Projet.objects.get(
            code_projet="DEMO-S4"
        )

        # Aucun doublon après deux exécutions
        self.assertEqual(
            Tache.objects.filter(projet=projet).count(),
            3
        )

        self.assertEqual(
            Affectation.objects.filter(
                tache__projet=projet
            ).count(),
            2
        )

        self.assertEqual(
            SaisieTemps.objects.filter(
                feuille__projet=projet
            ).count(),
            2
        )

        # Aucun compte supplémentaire
        self.assertEqual(
            Utilisateur.objects.count(),
            2
        )
