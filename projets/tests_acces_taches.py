"""Tests de la carte A1 (Sprint 4) : adresses des tâches et droits d'accès (énoncé 2.2, US-15, US-17)."""

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-S4-A1"


class AccesTachesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code):
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name=code,
                role=Role.objects.get(code_role=code),
            )

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE)        # gestionnaire du projet
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE)        # autre gestionnaire
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR)       # affectée à la tâche
        cls.leo = creer("leo@lag.example", Role.Code.DEVELOPPEUR)           # affectation retirée

        cls.projet = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)
        cls.autre_projet = Projet.objects.create(code_projet="P-002", titre="Mobile", gestionnaire=cls.paul)
        cls.tache = Tache.objects.create(projet=cls.projet, nom_tache="Conception")
        cls.tache_autre_projet = Tache.objects.create(projet=cls.autre_projet, nom_tache="Écran")
        Affectation.objects.create(tache=cls.tache, utilisateur=cls.marie)
        Affectation.objects.create(tache=cls.tache, utilisateur=cls.leo, est_active=False)

        cls.url_creer = reverse("tache_creer", args=[cls.projet.pk])
        cls.url_detail = reverse("tache_detail", args=[cls.tache.pk])
        cls.url_affectations = reverse("tache_affectations", args=[cls.tache.pk])
        cls.url_statut = reverse("tache_statut", args=[cls.tache.pk])
        cls.url_arborescence = reverse("projet_arborescence", args=[cls.projet.pk])
        cls.url_kanban = reverse("projet_kanban", args=[cls.projet.pk])
        cls.pages = [cls.url_creer, cls.url_detail, cls.url_affectations, cls.url_arborescence, cls.url_kanban]

    def statut_get(self, utilisateur, url):
        self.client.force_login(utilisateur)
        return self.client.get(url).status_code

    def test_visiteur_redirige_vers_la_connexion(self):
        for url in self.pages:
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertRedirects(reponse, f"{reverse('connexion')}?next={url}", fetch_redirect_response=False)
        reponse = self.client.post(self.url_statut, {"statut": "ACTIVE"})
        self.assertEqual(reponse.status_code, 302)

    def test_gestionnaire_du_projet_et_admin_accedent_a_tout(self):
        for utilisateur in (self.gina, self.admin):
            for url in self.pages:
                with self.subTest(utilisateur=utilisateur.email, url=url):
                    self.assertEqual(self.statut_get(utilisateur, url), 200)

    def test_autre_gestionnaire_en_lecture_seule(self):
        # Énoncé 2.2 : lecture seule sur les projets des autres.
        for url in (self.url_detail, self.url_arborescence, self.url_kanban):
            with self.subTest(url=url):
                self.assertEqual(self.statut_get(self.paul, url), 200)
        for url in (self.url_creer, self.url_affectations):
            with self.subTest(url=url):
                self.assertEqual(self.statut_get(self.paul, url), 403)
        self.assertEqual(self.client.post(self.url_statut, {"statut": "ACTIVE"}).status_code, 403)

    def test_indicateur_peut_modifier(self):
        attendus = [(self.gina, True), (self.admin, True), (self.paul, False)]
        for utilisateur, attendu in attendus:
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                self.assertIs(self.client.get(self.url_kanban).context["peut_modifier"], attendu)

    def test_developpeur_affecte_voit_seulement_la_fiche_de_sa_tache(self):
        self.assertEqual(self.statut_get(self.marie, self.url_detail), 200)
        for url in (self.url_creer, self.url_affectations, self.url_arborescence, self.url_kanban):
            with self.subTest(url=url):
                self.assertEqual(self.statut_get(self.marie, url), 403)
        self.assertEqual(self.statut_get(self.marie, reverse("tache_detail", args=[self.tache_autre_projet.pk])), 403)

    def test_affectation_retiree_ne_donne_plus_acces(self):
        self.assertEqual(self.statut_get(self.leo, self.url_detail), 403)

    def test_changement_de_statut_seulement_en_post(self):
        self.assertEqual(self.statut_get(self.gina, self.url_statut), 405)

    def test_changement_de_statut_revient_a_une_adresse_sure(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url_statut, {"statut": "ACTIVE", "next": self.url_kanban})
        self.assertRedirects(reponse, self.url_kanban, fetch_redirect_response=False)
        reponse = self.client.post(self.url_statut, {"statut": "ACTIVE", "next": "https://pirate.example/"})
        self.assertRedirects(reponse, self.url_detail, fetch_redirect_response=False)

    def test_sous_tache_parent_du_meme_projet(self):
        self.client.force_login(self.gina)
        reponse = self.client.get(f"{self.url_creer}?parent={self.tache.pk}")
        self.assertEqual(reponse.context["parent"], self.tache)
        for parent in (self.tache_autre_projet.pk, "abc", 99999):
            with self.subTest(parent=parent):
                self.assertEqual(self.client.get(f"{self.url_creer}?parent={parent}").status_code, 404)

    def test_projet_ou_tache_inexistant(self):
        self.client.force_login(self.gina)
        self.assertEqual(self.client.get(reverse("projet_kanban", args=[99999])).status_code, 404)
        self.assertEqual(self.client.get(reverse("tache_detail", args=[99999])).status_code, 404)
