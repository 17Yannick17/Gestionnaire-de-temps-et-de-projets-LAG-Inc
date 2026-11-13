"""Tests de la carte A1 : accueil public et redirection de chaque rôle vers son espace."""

from django.test import TestCase
from django.urls import reverse

from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-A1"


class AccueilTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code_role):
            role = Role.objects.create(code_role=code_role)
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name=code_role, role=role,
            )

        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.gestionnaire = creer("gestionnaire@lag.example", Role.Code.GESTIONNAIRE)
        cls.developpeur = creer("developpeur@lag.example", Role.Code.DEVELOPPEUR)

    def test_visiteur_voit_l_accueil_public(self):
        reponse = self.client.get(reverse("accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "accueil.html")
        self.assertContains(reponse, reverse("connexion"))
        self.assertContains(reponse, reverse("inscription"))

    def test_chaque_role_est_redirige_vers_son_espace(self):
        espaces = [
            (self.admin, "compte_creer"),
            (self.gestionnaire, "tableau_de_bord"),
            (self.developpeur, "taches_liste"),
        ]
        for utilisateur, route in espaces:
            with self.subTest(role=utilisateur.role.code_role):
                self.client.force_login(utilisateur)
                reponse = self.client.get(reverse("accueil"))
                self.assertRedirects(reponse, reverse(route), fetch_redirect_response=False)

    def test_connexion_du_gestionnaire_mene_a_son_tableau_de_bord(self):
        reponse = self.client.post(
            reverse("connexion"),
            {"username": "gestionnaire@lag.example", "password": MOT_DE_PASSE_TEST},
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.redirect_chain[-1][0], reverse("tableau_de_bord"))

    def test_utilisateur_connecte_qui_ouvre_la_connexion_est_renvoye_vers_l_accueil(self):
        self.client.force_login(self.developpeur)
        reponse = self.client.get(reverse("connexion"))
        self.assertRedirects(reponse, reverse("accueil"), fetch_redirect_response=False)
