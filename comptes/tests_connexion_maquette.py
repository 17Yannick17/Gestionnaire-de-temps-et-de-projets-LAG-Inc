"""
Tests des écrans d'accès de la maquette v3 : connexion refusée (06), compte en attente (07),
création refusée (08) et courriel déjà connu à l'inscription (04).
"""

from django.test import TestCase
from django.urls import reverse

from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-acces"


class ConnexionMaquetteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        developpeur = Role.objects.get(code_role=Role.Code.DEVELOPPEUR)
        cls.kadiata = Utilisateur.objects.create_user(
            "kadiata.ba@lag.example", MOT_DE_PASSE_TEST, first_name="Kadiata", last_name="Ba", role=developpeur,
            is_active=False, statut_demande=Utilisateur.StatutDemande.EN_ATTENTE)
        cls.mark = Utilisateur.objects.create_user(
            "mark.carney@lag.example", MOT_DE_PASSE_TEST, first_name="Mark", last_name="Carney", role=developpeur,
            is_active=False, statut_demande=Utilisateur.StatutDemande.REFUSEE)

    def _connexion(self, courriel, mot_de_passe):
        return self.client.post(reverse("connexion"), {"username": courriel, "password": mot_de_passe})

    def test_compte_en_attente(self):
        reponse = self._connexion("kadiata.ba@lag.example", MOT_DE_PASSE_TEST)
        self.assertContains(reponse, "Votre compte attend l'approbation de l'administrateur.")
        self.assertContains(reponse, "connexion__alerte--attente")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_creation_refusee(self):
        reponse = self._connexion("mark.carney@lag.example", MOT_DE_PASSE_TEST)
        self.assertContains(reponse, "La création de votre compte a été refusée.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_mauvais_mot_de_passe_ne_revele_rien(self):
        # Sans le bon mot de passe, un compte en attente reçoit le même message qu'un courriel inconnu.
        for courriel in ("kadiata.ba@lag.example", "inconnu@lag.example"):
            with self.subTest(courriel=courriel):
                reponse = self._connexion(courriel, "pas-le-bon")
                self.assertContains(reponse, "Ce courriel et ce mot de passe ne correspondent à aucun compte actif.")
                self.assertNotContains(reponse, "attend l'approbation")

    def test_inscription_avec_un_courriel_connu(self):
        donnees = {"first_name": "Kadiata", "last_name": "Ba", "email": "kadiata.ba@lag.example",
                   "password1": "Un-mot-de-passe-solide-42", "password2": "Un-mot-de-passe-solide-42"}
        reponse = self.client.post(reverse("inscription"), donnees)
        self.assertContains(reponse, "Ce courriel a déjà un compte en attente d'approbation.")
        donnees["email"] = "mark.carney@lag.example"
        reponse = self.client.post(reverse("inscription"), donnees)
        self.assertContains(reponse, f'Ce courriel a déjà un compte. <a href="{reverse("connexion")}">Connectez-vous</a>')
        self.assertContains(reponse, "Courriel : ce courriel a déjà un compte")
