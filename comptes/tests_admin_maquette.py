"""
Écran Utilisateurs de l'administrateur, fidèle aux PNG 12 à 18 de la maquette v3 :
onglets Comptes, Demandes (n) et Historique, ordre des comptes, confirmations, message après une décision.
"""

from django.test import TestCase
from django.urls import reverse

from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-admin"


def compte(courriel, prenom, nom, code, actif=True, statut="APPROUVEE"):
    u = Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom,
                                        role=Role.objects.get(code_role=code))
    u.is_active = actif
    u.statut_demande = statut
    u.save()
    return u


class EcranAdminMaquetteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mark = compte("mark.carney@lag.example", "Mark", "Carney", Role.Code.DEVELOPPEUR, actif=False)
        cls.julien = compte("julien.zongo@lag.example", "Julien", "Zongo", Role.Code.DEVELOPPEUR)
        cls.mickael = compte("mickael.brassard@lag.example", "Mickael", "Brassard", Role.Code.GESTIONNAIRE)
        cls.admin = compte("oussama.jebbar@lag.example", "Oussama", "Jebbar", Role.Code.ADMIN)
        cls.admin.is_superuser = True  # comme le compte créé par createsuperuser
        cls.admin.save()
        cls.arda = compte("arda.guler@lag.example", "Arda", "Guler", Role.Code.DEVELOPPEUR, actif=False, statut="EN_ATTENTE")
        cls.kadiata = compte("kadiata.ba@lag.example", "Kadiata", "Ba", Role.Code.DEVELOPPEUR, actif=False, statut="EN_ATTENTE")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_comptes_dans_l_ordre_de_la_maquette(self):
        html = self.client.get(reverse("compte_creer")).content.decode()
        # Administrateur, gestionnaires, développeurs ; compte inactif en dernier.
        positions = [html.index(nom) for nom in ("Oussama Jebbar", "Mickael Brassard", "Julien Zongo", "Mark Carney")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Demandes (2)", html)
        self.assertIn(">Historique</a>", html)
        self.assertIn("Réinitialiser", html)
        # Action de Mark Carney : depuis la carte A1 du Sprint 5, un formulaire POST vers compte_activer.
        self.assertIn(f'action="{reverse("compte_activer", args=[self.mark.pk])}"', html)
        self.assertIn(">Activer</button>", html)

    def test_demandes_avec_confirmations(self):
        html = self.client.get(reverse("compte_creer") + "?onglet=demandes").content.decode()
        self.assertIn('id="dialogue-approuver"', html)
        self.assertIn("Approuver la demande d'Arda Guler ?", html)
        self.assertIn("Refuser la demande d'Arda Guler ?", html)
        self.assertIn("Flèches haut et bas pour parcourir", html)
        self.assertIn("Le rôle se modifie ensuite dans l'onglet Comptes.", html)

    def test_message_sous_les_onglets_avec_la_demande_suivante(self):
        reponse = self.client.post(reverse("demande_refuser", args=[self.arda.pk]), follow=True)
        html = reponse.content.decode()
        self.assertIn("Demande d&#x27;Arda Guler refusée.", html)
        self.assertIn("Demande suivante : Kadiata Ba.", html)
        self.assertIn('class="lag-adm-message"', html)
        self.assertLess(html.index("lag-adm-onglets"), html.index("lag-adm-message"))

    def test_aucune_demande_puis_historique(self):
        self.client.post(reverse("demande_refuser", args=[self.arda.pk]))
        self.client.post(reverse("demande_approuver", args=[self.kadiata.pk]), {"role": Role.Code.DEVELOPPEUR})
        html = self.client.get(reverse("compte_creer") + "?onglet=demandes").content.decode()
        self.assertIn("Aucune demande en attente.", html)
        self.assertIn("?onglet=historique", html)
        html = self.client.get(reverse("compte_creer") + "?onglet=historique").content.decode()
        self.assertIn("Historique des demandes", html)
        self.assertIn("Arda Guler", html)
        self.assertIn("Refusée", html)
        self.assertNotIn("Oussama Jebbar</span><span", html)  # le superutilisateur n'est pas une demande
