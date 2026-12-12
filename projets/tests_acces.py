"""Tests de la carte A1 : routes du gestionnaire (tableau de bord, création de projet) et accès par rôle."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Projet

MOT_DE_PASSE_TEST = "motdepasse-test-A1"


class EspaceGestionnaireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, role):
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name="Test", role=role,
            )

        role_gestionnaire = Role.objects.get(
            code_role=Role.Code.GESTIONNAIRE
        )

        role_admin = Role.objects.get(
            code_role=Role.Code.ADMIN
        )

        role_developpeur = Role.objects.get(
            code_role=Role.Code.DEVELOPPEUR
        )

        cls.admin = creer("admin@lag.example", role_admin)
        cls.developpeur = creer("dev@lag.example", role_developpeur)
        cls.gina = creer("gina@lag.example", role_gestionnaire)
        cls.autre = creer("autre@lag.example", role_gestionnaire)

        Projet.objects.create(
            code_projet="P-001", titre="Projet de Gina A", gestionnaire=cls.gina,
            date_echeance=date(2026, 12, 15),
        )
        Projet.objects.create(
            code_projet="P-002", titre="Projet de Gina B", gestionnaire=cls.gina,
            date_echeance=date(2026, 12, 1),
        )
        # Sans échéance, avec le plus petit code : seul nulls_last peut le placer en dernier.
        Projet.objects.create(code_projet="P-000", titre="Projet de Gina sans échéance", gestionnaire=cls.gina)
        Projet.objects.create(code_projet="M-001", titre="Modèle de Gina", gestionnaire=cls.gina, est_template=True)
        Projet.objects.create(code_projet="P-900", titre="Projet d'un autre", gestionnaire=cls.autre)

        cls.routes = [reverse("tableau_de_bord"), reverse("projet_creer")]

    def test_visiteur_redirige_vers_la_connexion(self):
        for url in self.routes:
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertRedirects(
                    reponse, f"{reverse('connexion')}?next={url}", fetch_redirect_response=False,
                )

    def test_developpeur_refuse(self):
        self.client.force_login(self.developpeur)
        for url in self.routes:
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertEqual(reponse.status_code, 403)
                self.assertContains(
                    reponse, "Accès refusé", status_code=403
                )

    def test_admin_accede_aux_deux_pages(self):
        self.client.force_login(self.admin)
        for url in self.routes:
            with self.subTest(url=url):
                self.assertEqual(
                    self.client.get(url).status_code, 200
                )

    def test_admin_consulte_tous_les_projets(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse("tableau_de_bord"))
        self.assertEqual(reponse.status_code, 200)

        codes = [
            projet.code_projet
            for projet in reponse.context["projets"]
        ]

        self.assertCountEqual(
            codes, ["P-001", "P-002", "P-000", "P-900"]
        )

    def test_admin_peut_selectionner_un_projet(self):
        self.client.force_login(self.admin)
        projet = Projet.objects.get(code_projet="P-900")

        reponse = self.client.get(
            reverse("tableau_de_bord"),
            {"projet": projet.pk}
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["projet"], projet)
        self.assertIn("bilan", reponse.context)

    def test_admin_ne_peut_pas_selectionner_un_modele(self):
        self.client.force_login(self.admin)
        modele = Projet.objects.get(code_projet="M-001")

        reponse = self.client.get(
            reverse("tableau_de_bord"),
            {"projet": modele.pk}
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertIsNotNone(reponse.context["projet"])
        self.assertNotEqual(reponse.context["projet"], modele)
        self.assertFalse(reponse.context["projet"].est_template)

    def test_gestionnaire_accede_aux_deux_pages(self):
        self.client.force_login(self.gina)
        for url in self.routes:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_tableau_de_bord_montre_ses_projets_tries_par_echeance(self):
        # Seulement ses projets (pas M-001, un modèle, ni P-900, d'un autre gestionnaire),
        # du plus proche au plus lointain, les projets sans échéance à la fin.
        self.client.force_login(self.gina)
        reponse = self.client.get(reverse("tableau_de_bord"))
        codes = [projet.code_projet for projet in reponse.context["projets"]]
        self.assertEqual(codes, ["P-002", "P-001", "P-000"])
