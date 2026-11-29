"""Tests de la carte A1 (Sprint 5) : adresses et droits pour modifier un projet ou une tâche et gérer les modèles."""

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-S5-A1"


class AccesSprint5Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code):
            return Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name=code,
                                                   role=Role.objects.get(code_role=code))

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE)    # gestionnaire du projet, créatrice du modèle
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE)    # autre gestionnaire
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR)   # affectée à la tâche

        cls.projet = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)
        cls.modele = Projet.objects.create(code_projet="MOD-WEB", titre="Site web", gestionnaire=cls.gina, est_template=True)
        cls.autre_modele = Projet.objects.create(code_projet="MOD-APP", titre="Application", gestionnaire=cls.paul,
                                                 est_template=True)
        cls.tache = Tache.objects.create(projet=cls.projet, nom_tache="Conception")
        Affectation.objects.create(tache=cls.tache, utilisateur=cls.marie)

        cls.urls_projet = [reverse(n, args=[cls.projet.pk]) for n in ("projet_modifier", "projet_supprimer", "projet_modele")]
        cls.url_tache = reverse("tache_modifier", args=[cls.tache.pk])
        cls.url_modeles = reverse("modeles_liste")
        cls.url_supprimer_modele = reverse("modele_supprimer", args=[cls.modele.pk])

    def statut(self, utilisateur, url, methode="get"):
        self.client.force_login(utilisateur)
        return getattr(self.client, methode)(url).status_code

    def test_adresses_du_contrat(self):
        self.assertEqual(reverse("projet_modifier", args=[3]), "/projets/3/modifier/")
        self.assertEqual(reverse("projet_supprimer", args=[3]), "/projets/3/supprimer/")
        self.assertEqual(reverse("projet_modele", args=[3]), "/projets/3/modele/")
        self.assertEqual(reverse("tache_modifier", args=[3]), "/projets/taches/3/modifier/")
        self.assertEqual(reverse("modeles_liste"), "/projets/modeles/")
        self.assertEqual(reverse("modele_supprimer", args=[3]), "/projets/modeles/3/supprimer/")

    def test_visiteur_renvoye_vers_la_connexion(self):
        for url in self.urls_projet + [self.url_tache, self.url_modeles, self.url_supprimer_modele]:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('connexion')}?next={url}", fetch_redirect_response=False)

    def test_projet_et_tache_reserves_au_gestionnaire_du_projet_et_a_l_admin(self):
        for url in self.urls_projet + [self.url_tache]:
            with self.subTest(url=url):
                self.assertEqual(self.statut(self.gina, url), 200)
                self.assertEqual(self.statut(self.admin, url), 200)
                self.assertEqual(self.statut(self.paul, url), 403)    # lecture seule ailleurs (US-66, US-67)
                self.assertEqual(self.statut(self.marie, url), 403)   # même affectée à la tâche
                self.assertEqual(self.statut(self.paul, url, "post"), 403)

    def test_gabarits_et_donnees_de_base(self):
        self.client.force_login(self.gina)
        attendus = ["projets/projet_modifier.html", "projets/projet_supprimer.html", "projets/projet_modele.html"]
        for url, gabarit in zip(self.urls_projet, attendus):
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertTemplateUsed(reponse, gabarit)
                self.assertEqual(reponse.context["projet"], self.projet)
        reponse = self.client.get(self.url_tache)
        self.assertTemplateUsed(reponse, "projets/tache_modifier.html")
        self.assertEqual((reponse.context["tache"], reponse.context["projet"]), (self.tache, self.projet))

    def test_un_modele_n_est_pas_un_projet(self):
        self.client.force_login(self.gina)
        for nom in ("projet_modifier", "projet_supprimer", "projet_modele"):
            with self.subTest(nom=nom):
                self.assertEqual(self.client.get(reverse(nom, args=[self.modele.pk])).status_code, 404)
        # Et l'inverse : un projet n'est pas un modèle.
        self.assertEqual(self.client.get(reverse("modele_supprimer", args=[self.projet.pk])).status_code, 404)

    def test_liste_des_modeles(self):
        self.assertEqual(self.statut(self.marie, self.url_modeles), 403)
        for utilisateur in (self.gina, self.paul, self.admin):
            with self.subTest(utilisateur=utilisateur.email):
                self.assertEqual(self.statut(utilisateur, self.url_modeles), 200)
        self.client.force_login(self.paul)
        contexte = self.client.get(self.url_modeles).context
        self.assertEqual(contexte["modeles"], [self.autre_modele, self.modele])  # par code ; jamais un vrai projet
        self.assertEqual(contexte["modele_choisi"], self.autre_modele)
        choisi = self.client.get(f"{self.url_modeles}?modele={self.modele.pk}").context["modele_choisi"]
        self.assertEqual(choisi, self.modele)

    def test_suppression_d_un_modele(self):
        self.assertEqual(self.statut(self.gina, self.url_supprimer_modele), 200)   # sa créatrice
        self.assertEqual(self.statut(self.admin, self.url_supprimer_modele), 200)
        self.assertEqual(self.statut(self.paul, self.url_supprimer_modele), 403)
        self.assertEqual(self.statut(self.paul, self.url_supprimer_modele, "post"), 403)
        self.assertEqual(self.statut(self.marie, self.url_supprimer_modele), 403)
        self.client.force_login(self.gina)
        # Depuis la carte A3 : sans le code du modèle, rien n'est supprimé ; avec le code, retour à la liste.
        self.assertEqual(self.client.post(self.url_supprimer_modele).status_code, 200)
        self.assertTrue(Projet.objects.filter(pk=self.modele.pk).exists())
        reponse = self.client.post(self.url_supprimer_modele, {"code": "MOD-WEB"})
        self.assertRedirects(reponse, self.url_modeles, fetch_redirect_response=False)
        self.assertFalse(Projet.objects.filter(pk=self.modele.pk).exists())
