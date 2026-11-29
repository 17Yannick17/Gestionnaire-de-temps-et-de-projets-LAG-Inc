"""Tests de la création d'un projet (cartes A2 et A3) : règles du formulaire, appartenance et accès par rôle."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .forms import ProjetForm
from .models import Projet

MOT_DE_PASSE_TEST = "motdepasse-test-A2"


def donnees(**changements):
    valeurs = {
        "code_projet": "P-100",
        "titre": "Refonte du site",
        "description": "Nouvelle version du site public.",
        "date_debut": "2026-12-01",
        "date_echeance": "2026-12-15",
        "heures_estimees_totales": "120.5",
    }
    valeurs.update(changements)
    return valeurs


class BaseProjetCreer(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code_role):
            role, _ = Role.objects.get_or_create(code_role=code_role)
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name="Test", last_name=code_role, role=role,
            )

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE)
        cls.autre = creer("autre@lag.example", Role.Code.GESTIONNAIRE)
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.developpeur = creer("dev@lag.example", Role.Code.DEVELOPPEUR)
        cls.url = reverse("projet_creer")


class ProjetFormTests(BaseProjetCreer):
    def test_donnees_valides(self):
        form = ProjetForm(data=donnees())
        self.assertTrue(form.is_valid(), form.errors)

    def test_seuls_les_six_champs_du_contrat(self):
        self.assertEqual(
            list(ProjetForm().fields),
            ["code_projet", "titre", "description", "date_debut", "date_echeance", "heures_estimees_totales"],
        )

    def test_code_et_titre_obligatoires(self):
        form = ProjetForm(data=donnees(code_projet=" ", titre=""))
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"code_projet", "titre"})

    def test_code_deja_utilise_refuse(self):
        Projet.objects.create(code_projet="P-100", titre="Existant", gestionnaire=self.autre)
        form = ProjetForm(data=donnees())
        self.assertFalse(form.is_valid())
        self.assertIn("déjà utilisé", form.errors["code_projet"][0])

    def test_echeance_avant_le_debut_refusee(self):
        form = ProjetForm(data=donnees(date_debut="2026-12-15", date_echeance="2026-12-01"))
        self.assertFalse(form.is_valid())
        self.assertIn("date_echeance", form.errors)

    def test_dates_facultatives(self):
        form = ProjetForm(data=donnees(date_debut="", date_echeance=""))
        self.assertTrue(form.is_valid(), form.errors)

    def test_budget_negatif_refuse(self):
        form = ProjetForm(data=donnees(heures_estimees_totales="-5"))
        self.assertFalse(form.is_valid())
        self.assertIn("heures_estimees_totales", form.errors)


class ProjetCreerVueTests(BaseProjetCreer):
    def test_gestionnaire_voit_le_formulaire(self):
        self.client.force_login(self.gina)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertIsInstance(reponse.context["form"], ProjetForm)

    def test_creation_valide_appartient_au_gestionnaire_connecte(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, donnees(), follow=True)
        self.assertRedirects(reponse, reverse("tableau_de_bord"))
        self.assertContains(reponse, "Projet P-100 créé.")
        projet = Projet.objects.get(code_projet="P-100")
        self.assertEqual(projet.gestionnaire, self.gina)
        self.assertEqual(projet.titre, "Refonte du site")
        self.assertEqual(projet.date_echeance, date(2026, 12, 15))
        self.assertEqual(projet.heures_estimees_totales, Decimal("120.50"))
        self.assertEqual(projet.statut, Projet.Statut.ACTIF)
        self.assertFalse(projet.est_template)

    def test_le_nouveau_projet_apparait_au_tableau_de_bord(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, donnees(), follow=True)
        self.assertContains(reponse, "P-100")

    def test_gestionnaire_et_statut_envoyes_dans_le_formulaire_sont_ignores(self):
        self.client.force_login(self.gina)
        self.client.post(
            self.url,
            donnees(gestionnaire=self.autre.pk, statut="TERMINE", est_template="on"),
        )
        projet = Projet.objects.get(code_projet="P-100")
        self.assertEqual(projet.gestionnaire, self.gina)
        self.assertEqual(projet.statut, Projet.Statut.ACTIF)
        self.assertFalse(projet.est_template)

    def test_donnees_invalides_reaffichent_le_formulaire_sans_creer(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, donnees(code_projet="", titre=""))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Le projet n'a pas été créé.")
        self.assertContains(reponse, "Indiquez le code du projet.")
        self.assertEqual(Projet.objects.count(), 0)

    def test_code_deja_utilise_affiche_l_erreur(self):
        Projet.objects.create(code_projet="P-100", titre="Existant", gestionnaire=self.autre)
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, donnees())
        self.assertContains(reponse, "Ce code de projet est déjà utilisé.")
        self.assertEqual(Projet.objects.count(), 1)

    def test_developpeur_refuse_et_admin_sans_gestionnaire(self):
        self.client.force_login(self.developpeur)
        self.assertEqual(self.client.post(self.url, donnees()).status_code, 403)
        # Depuis le Sprint 5 (US-65, carte A4) : l'administrateur doit choisir le gestionnaire du projet.
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, donnees())
        self.assertEqual(reponse.context["form"].errors["gestionnaire"], ["Choisissez le gestionnaire responsable."])
        self.assertEqual(Projet.objects.count(), 0)

    def test_visiteur_redirige_vers_la_connexion_sans_creer(self):
        reponse = self.client.post(self.url, donnees())
        self.assertRedirects(reponse, f"{reverse('connexion')}?next={self.url}", fetch_redirect_response=False)
        self.assertEqual(Projet.objects.count(), 0)
