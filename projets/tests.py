"""Tests de la vue des tâches (énoncé 2.2 : un employé ne voit que ses tâches)."""

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-taches"


class TachesListeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        role_gestionnaire = Role.objects.get(
            code_role=Role.Code.GESTIONNAIRE
        )

        role_employe = Role.objects.get(
            code_role=Role.Code.DEVELOPPEUR
        )
        gestionnaire = Utilisateur.objects.create_user(
            "gestionnaire@lag.example", MOT_DE_PASSE_TEST,
            first_name="Gina", last_name="Gestion", role=role_gestionnaire,
        )
        cls.marie = Utilisateur.objects.create_user(
            "marie@lag.example", MOT_DE_PASSE_TEST,
            first_name="Marie", last_name="Tremblay", role=role_employe,
        )
        cls.paul = Utilisateur.objects.create_user(
            "paul@lag.example", MOT_DE_PASSE_TEST,
            first_name="Paul", last_name="Roy", role=role_employe,
        )
        projet = Projet.objects.create(code_projet="P-001", titre="Refonte", gestionnaire=gestionnaire)
        tache_marie = Tache.objects.create(projet=projet, nom_tache="Tâche de Marie")
        tache_paul = Tache.objects.create(projet=projet, nom_tache="Tâche de Paul")
        tache_retiree = Tache.objects.create(projet=projet, nom_tache="Tâche retirée à Marie")
        Affectation.objects.create(tache=tache_marie, utilisateur=cls.marie)
        Affectation.objects.create(tache=tache_paul, utilisateur=cls.paul)
        Affectation.objects.create(tache=tache_retiree, utilisateur=cls.marie, est_active=False)

    def test_employe_voit_seulement_ses_taches(self):
        self.client.force_login(self.marie)
        reponse = self.client.get(reverse("taches_liste"))
        self.assertEqual(reponse.status_code, 200)
        noms = [tache.nom_tache for tache in reponse.context["taches"]]
        self.assertEqual(noms, ["Tâche de Marie"])

    def test_affectation_inactive_n_affiche_pas_la_tache(self):
        self.client.force_login(self.marie)
        reponse = self.client.get(reverse("taches_liste"))
        self.assertNotContains(reponse, "Tâche retirée à Marie")