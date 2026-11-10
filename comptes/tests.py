"""Tests de la création de compte (carte J3) : US-50, US-51, US-63, ENF-SEC-01."""

from django.test import TestCase, override_settings
from django.urls import include, path, reverse

from .forms import CreationCompteForm
from .models import Role, Utilisateur

# Routes minimales pour les tests, en attendant config/urls.py complet (carte A1b).
urlpatterns = [
    path("comptes/", include("comptes.urls")),
]

MOT_DE_PASSE_TEST = "motdepasse-test-J3"


def donnees(**changements):
    valeurs = {
        "first_name": "Kadiata",
        "last_name": "Ba",
        "email": "kadiata.ba@lag.example",
        "role": Role.Code.EMPLOYE,
    }
    valeurs.update(changements)
    return valeurs


class BaseComptes(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.role_admin = Role.objects.create(code_role=Role.Code.ADMIN, description="Administrateur système")
        cls.role_employe = Role.objects.create(code_role=Role.Code.EMPLOYE, description="Employé")
        cls.admin = Utilisateur.objects.create_user(
            "oussama.jebbar@lag.example", MOT_DE_PASSE_TEST,
            first_name="Oussama", last_name="Jebbar", role=cls.role_admin,
        )
        cls.employe = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST,
            first_name="Julien", last_name="Zongo", role=cls.role_employe,
        )


class CreationCompteFormTests(BaseComptes):
    def test_cree_un_compte_employe_avec_mot_de_passe_hache(self):
        form = CreationCompteForm(data=donnees(email="  Kadiata.Ba@LAG.example "))
        self.assertTrue(form.is_valid(), form.errors)
        compte = form.save()
        compte.refresh_from_db()
        self.assertEqual(compte.email, "kadiata.ba@lag.example")
        self.assertEqual(compte.role.code_role, Role.Code.EMPLOYE)
        self.assertTrue(compte.is_active)
        # ENF-SEC-01 : seul un hachage est enregistré, et il est utilisable pour une réinitialisation.
        self.assertTrue(compte.has_usable_password())
        self.assertTrue(compte.password.startswith(("pbkdf2_", "argon2", "bcrypt", "md5")))

    def test_cree_le_role_gestionnaire_s_il_manque(self):
        form = CreationCompteForm(data=donnees(role=Role.Code.GESTIONNAIRE))
        self.assertTrue(form.is_valid(), form.errors)
        compte = form.save()
        self.assertEqual(compte.role.code_role, Role.Code.GESTIONNAIRE)
        self.assertEqual(Role.objects.filter(code_role=Role.Code.GESTIONNAIRE).count(), 1)

    def test_refuse_un_courriel_deja_utilise_meme_avec_majuscules(self):
        form = CreationCompteForm(data=donnees(email="Julien.Zongo@lag.example"))
        self.assertFalse(form.is_valid())
        self.assertIn("déjà utilisé", form.errors["email"][0])

    def test_refuse_le_role_administrateur_a_la_creation(self):
        form = CreationCompteForm(data=donnees(role=Role.Code.ADMIN))
        self.assertFalse(form.is_valid())
        self.assertIn("role", form.errors)

    def test_champs_obligatoires(self):
        form = CreationCompteForm(data={"first_name": " ", "last_name": "", "email": "", "role": ""})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"first_name", "last_name", "email", "role"})


@override_settings(ROOT_URLCONF=__name__)
class CompteCreerVueTests(BaseComptes):
    def setUp(self):
        self.url = reverse("compte_creer")

    def test_visiteur_non_connecte_redirige_vers_la_connexion(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 302)

    def test_employe_refuse_et_aucun_compte_cree(self):
        self.client.force_login(self.employe)
        avant = Utilisateur.objects.count()
        reponse = self.client.post(self.url, donnees())
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(Utilisateur.objects.count(), avant)

    def test_employe_voit_la_page_acces_refuse(self):
        # Page « Accès refusé » de la maquette 03 (templates/403.html), US-62.
        self.client.force_login(self.employe)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 403)
        self.assertContains(reponse, "Accès refusé", status_code=403)
        self.assertContains(reponse, "Seul l&#x27;administrateur peut gérer les utilisateurs.", status_code=403)
        self.assertContains(reponse, "Julien Zongo (Employé)", status_code=403)
        self.assertContains(reponse, f"Adresse demandée : {self.url}", status_code=403)
        self.assertContains(reponse, "Aucune donnée n'a été modifiée.", status_code=403)

    def test_admin_voit_la_liste_et_le_formulaire(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "julien.zongo@lag.example")
        self.assertContains(reponse, "Nouvel utilisateur")
        self.assertContains(reponse, "1 administrateur · 0 gestionnaire · 1 employé")

    def test_admin_cree_un_compte_qui_apparait_dans_la_liste(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, donnees(), follow=True)
        self.assertRedirects(reponse, self.url)
        self.assertContains(reponse, "Compte de Kadiata Ba créé.")
        self.assertContains(reponse, "kadiata.ba@lag.example")

    def test_admin_courriel_en_double_affiche_l_erreur_sans_creer(self):
        self.client.force_login(self.admin)
        avant = Utilisateur.objects.count()
        reponse = self.client.post(self.url, donnees(email="julien.zongo@lag.example"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Ce courriel est déjà utilisé par un autre compte.")
        self.assertContains(reponse, "Le compte n'a pas été créé.")
        self.assertEqual(Utilisateur.objects.count(), avant)


class ConnexionTests(TestCase):
    """Carte A2 : US-59 (connexion) et US-61 (déconnexion)."""

    @classmethod
    def setUpTestData(cls):
        role_employe = Role.objects.create(code_role=Role.Code.EMPLOYE)
        cls.employe = Utilisateur.objects.create_user(
            "marie@lag.example", MOT_DE_PASSE_TEST,
            first_name="Marie", last_name="Tremblay", role=role_employe,
        )
        cls.inactif = Utilisateur.objects.create_user(
            "ancien@lag.example", MOT_DE_PASSE_TEST,
            first_name="Ancien", last_name="Employé", role=role_employe,
            is_active=False,
        )

    def connecter(self, courriel, mot_de_passe):
        return self.client.post(
            reverse("connexion"),
            {"username": courriel, "password": mot_de_passe},
        )

    def test_bons_identifiants_ouvrent_la_session(self):
        reponse = self.connecter("marie@lag.example", MOT_DE_PASSE_TEST)
        self.assertRedirects(reponse, reverse("accueil"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.employe.pk)

    def test_mauvais_mot_de_passe_refuse_sans_session(self):
        reponse = self.connecter("marie@lag.example", "mauvais-mot-de-passe")
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_compte_inactif_refuse_sans_session(self):
        # Bon mot de passe : le refus vient donc du statut du compte (US-55, US-59).
        reponse = self.connecter("ancien@lag.example", MOT_DE_PASSE_TEST)
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deconnexion_ferme_la_session(self):
        self.client.force_login(self.employe)
        reponse = self.client.post(reverse("deconnexion"))
        self.assertRedirects(reponse, reverse("connexion"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deconnexion_par_simple_lien_refusee(self):
        # Django 5 n'accepte la déconnexion qu'en POST (contrat C0, section 3).
        self.client.force_login(self.employe)
        reponse = self.client.get(reverse("deconnexion"))
        self.assertEqual(reponse.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
