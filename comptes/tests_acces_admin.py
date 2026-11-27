"""Tests de la carte A1 (Sprint 5) : adresses et droits de la gestion des comptes (US-52 à 58, US-62, US-64)."""

from django.test import TestCase
from django.urls import reverse

from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-S5-A1"


def creer(courriel, code, prenom="Test", statut=Utilisateur.StatutDemande.APPROUVEE, actif=True):
    compte = Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=code,
                                             role=Role.objects.get(code_role=code))
    compte.statut_demande, compte.is_active = statut, actif
    compte.save()
    return compte


class AccesGestionComptesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN, "Ada")
        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina")
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR, "Marie")
        cls.demande = creer("leo@lag.example", Role.Code.DEVELOPPEUR, "Léo",
                            statut=Utilisateur.StatutDemande.EN_ATTENTE, actif=False)
        cls.fenetres = [reverse(nom, args=[cls.marie.pk])
                        for nom in ("compte_modifier", "compte_mot_de_passe", "compte_supprimer")]
        cls.actions = [reverse(nom, args=[cls.marie.pk]) for nom in ("compte_activer", "compte_role")]

    def test_adresses_du_contrat(self):
        self.assertEqual(reverse("compte_modifier", args=[7]), "/comptes/utilisateurs/7/modifier/")
        self.assertEqual(reverse("compte_mot_de_passe", args=[7]), "/comptes/utilisateurs/7/mot-de-passe/")
        self.assertEqual(reverse("compte_supprimer", args=[7]), "/comptes/utilisateurs/7/supprimer/")
        self.assertEqual(reverse("compte_activer", args=[7]), "/comptes/utilisateurs/7/activer/")
        self.assertEqual(reverse("compte_role", args=[7]), "/comptes/utilisateurs/7/role/")

    def test_visiteur_renvoye_vers_la_connexion(self):
        for url in self.fenetres + self.actions:
            with self.subTest(url=url):
                reponse = self.client.post(url) if url in self.actions else self.client.get(url)
                self.assertRedirects(reponse, f"{reverse('connexion')}?next={url}", fetch_redirect_response=False)

    def test_gestionnaire_et_developpeur_refuses(self):
        for utilisateur in (self.gina, self.marie):
            self.client.force_login(utilisateur)
            for url in self.fenetres + self.actions:
                with self.subTest(utilisateur=utilisateur.email, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
                    self.assertEqual(self.client.post(url).status_code, 403)

    def test_fenetres_ouvertes_par_dessus_la_liste(self):
        self.client.force_login(self.admin)
        gabarits = ["comptes/compte_modifier.html", "comptes/compte_mot_de_passe.html", "comptes/compte_supprimer.html"]
        for url, gabarit in zip(self.fenetres, gabarits):
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertTemplateUsed(reponse, gabarit)
                self.assertEqual(reponse.context["cible"], self.marie)
                self.assertEqual(reponse.context["onglet"], "comptes")
                self.assertIn(self.gina, reponse.context["comptes"])  # la liste reste visible derrière la fenêtre

    def test_actions_de_la_liste_seulement_en_post(self):
        self.client.force_login(self.admin)
        for url in self.actions:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)
                self.assertRedirects(self.client.post(url), reverse("compte_creer"), fetch_redirect_response=False)

    def test_compte_inexistant_ou_demande_en_attente(self):
        self.client.force_login(self.admin)
        for nom in ("compte_modifier", "compte_mot_de_passe", "compte_supprimer"):
            with self.subTest(nom=nom):
                self.assertEqual(self.client.get(reverse(nom, args=[9999])).status_code, 404)
                # Une demande en attente se traite dans l'onglet Demandes, pas ici.
                self.assertEqual(self.client.get(reverse(nom, args=[self.demande.pk])).status_code, 404)
        for nom in ("compte_activer", "compte_role"):
            with self.subTest(nom=nom):
                self.assertEqual(self.client.post(reverse(nom, args=[self.demande.pk])).status_code, 404)

    def test_liste_des_comptes_inchangee(self):
        # Le contexte de la liste a été déplacé dans contexte_comptes : l'écran 12 garde ses onglets.
        self.client.force_login(self.admin)
        for onglet in ("comptes", "demandes", "historique"):
            with self.subTest(onglet=onglet):
                reponse = self.client.get(f"{reverse('compte_creer')}?onglet={onglet}")
                self.assertEqual(reponse.context["onglet"], onglet)
        self.assertIn(self.demande, self.client.get(reverse("compte_creer")).context["demandes"])
