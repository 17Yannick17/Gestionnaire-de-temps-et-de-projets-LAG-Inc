"""Tests de la carte A1 (Sprint 4) : adresses de la feuille de temps et des approbations, droits d'accès."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur
from projets.models import Projet

from .models import FeuilleTemps

MOT_DE_PASSE_TEST = "motdepasse-test-S4-A1"


class BaseTemps(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code):
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name=code,
                role=Role.objects.get(code_role=code),
            )

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE)
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE)
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR)
        cls.leo = creer("leo@lag.example", Role.Code.DEVELOPPEUR)
        projet = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)
        cls.feuille = FeuilleTemps.objects.create(
            employe=cls.marie, projet=projet, annee=2026, semaine_numero=47, statut=FeuilleTemps.Statut.SOUMISE,
        )
        cls.url_semaine = reverse("feuille_semaine", args=[2026, 47])
        cls.url_soumettre = reverse("feuille_soumettre", args=[2026, 47])
        cls.url_detail = reverse("feuille_detail", args=[cls.feuille.pk])
        cls.url_approuver = reverse("feuille_approuver", args=[cls.feuille.pk])
        cls.url_refuser = reverse("feuille_refuser", args=[cls.feuille.pk])


class FeuilleDeTempsAccesTests(BaseTemps):
    def test_feuille_renvoie_vers_la_semaine_en_cours(self):
        self.client.force_login(self.marie)
        annee, semaine, _ = date.today().isocalendar()
        reponse = self.client.get(reverse("feuille_temps"))
        self.assertRedirects(reponse, reverse("feuille_semaine", args=[annee, semaine]), fetch_redirect_response=False)

    def test_semaine_affichee_du_lundi_au_dimanche(self):
        self.client.force_login(self.marie)
        reponse = self.client.get(self.url_semaine)
        self.assertEqual(reponse.status_code, 200)
        jours = reponse.context["jours"]
        self.assertEqual((jours[0], jours[-1]), (date(2026, 11, 16), date(2026, 11, 22)))

    def test_semaines_voisines_traversent_l_annee(self):
        self.client.force_login(self.marie)
        reponse = self.client.get(reverse("feuille_semaine", args=[2026, 1]))
        self.assertEqual(reponse.context["semaine_precedente"], {"annee": 2025, "semaine": 52})
        self.assertEqual(reponse.context["semaine_suivante"], {"annee": 2026, "semaine": 2})

    def test_semaine_inexistante(self):
        self.client.force_login(self.marie)
        self.assertEqual(self.client.get(reverse("feuille_semaine", args=[2026, 54])).status_code, 404)

    def test_gestionnaire_et_admin_refuses(self):
        for utilisateur in (self.gina, self.admin):
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                self.assertEqual(self.client.get(reverse("feuille_temps")).status_code, 403)
                self.assertEqual(self.client.get(self.url_semaine).status_code, 403)
                self.assertEqual(self.client.post(self.url_soumettre).status_code, 403)

    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(self.url_semaine)
        self.assertRedirects(reponse, f"{reverse('connexion')}?next={self.url_semaine}", fetch_redirect_response=False)

    def test_soumission_seulement_en_post(self):
        self.client.force_login(self.marie)
        self.assertEqual(self.client.get(self.url_soumettre).status_code, 405)
        self.assertRedirects(self.client.post(self.url_soumettre), self.url_semaine, fetch_redirect_response=False)


class ApprobationsAccesTests(BaseTemps):
    def test_liste_des_approbations(self):
        attendus = [(self.gina, 200), (self.paul, 200), (self.admin, 200), (self.marie, 403)]
        for utilisateur, statut in attendus:
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                self.assertEqual(self.client.get(reverse("approbations")).status_code, statut)

    def test_detail_d_une_feuille(self):
        # Gestionnaire du projet, admin et propriétaire : oui. Autre gestionnaire, autre développeur : non (US-71).
        attendus = [(self.gina, 200), (self.admin, 200), (self.marie, 200), (self.paul, 403), (self.leo, 403)]
        for utilisateur, statut in attendus:
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                self.assertEqual(self.client.get(self.url_detail).status_code, statut)

    def test_peut_decider_seulement_sur_une_feuille_soumise_de_son_perimetre(self):
        attendus = [(self.gina, True), (self.admin, True), (self.marie, False)]
        for utilisateur, attendu in attendus:
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                self.assertIs(self.client.get(self.url_detail).context["peut_decider"], attendu)
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(statut=FeuilleTemps.Statut.BROUILLON)
        self.client.force_login(self.gina)
        self.assertIs(self.client.get(self.url_detail).context["peut_decider"], False)

    def test_decisions_reservees_au_perimetre_et_en_post(self):
        for url in (self.url_approuver, self.url_refuser):
            with self.subTest(url=url):
                FeuilleTemps.objects.filter(pk=self.feuille.pk).update(statut=FeuilleTemps.Statut.SOUMISE)
                self.client.force_login(self.paul)
                self.assertEqual(self.client.post(url, {"motif": "x"}).status_code, 403)
                self.client.force_login(self.marie)
                self.assertEqual(self.client.post(url, {"motif": "x"}).status_code, 403)
                self.client.force_login(self.gina)
                self.assertEqual(self.client.get(url).status_code, 405)
                retour = f"{reverse('approbations')}?semaine={self.feuille.annee}-{self.feuille.semaine_numero}"
                self.assertRedirects(self.client.post(url, {"motif": "x"}), retour, fetch_redirect_response=False)
