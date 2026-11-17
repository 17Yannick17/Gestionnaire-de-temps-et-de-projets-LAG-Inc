"""Tests de création de compte : mot de passe initial choisi par l’administrateur."""

from django.test import TestCase, override_settings
from django.urls import include, path, reverse

from .forms import CreationCompteForm
from .models import Role, Utilisateur

# Routes minimales pour les tests, en attendant config/urls.py complet (carte A1b).
urlpatterns = [
    path("comptes/", include("comptes.urls")),
]

MOT_DE_PASSE_TEST = "motdepasse-test-J3"
MOT_DE_PASSE_INITIAL = "Motdepasse-Initial-2026!"


def donnees(**changements):
    valeurs = {
        "first_name": "Kadiata",
        "last_name": "Ba",
        "email": "kadiata.ba@lag.example",
        "role": Role.Code.DEVELOPPEUR,
        "password1": MOT_DE_PASSE_INITIAL,
        "password2": MOT_DE_PASSE_INITIAL,
    }
    valeurs.update(changements)
    return valeurs


class BaseComptes(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.role_admin = Role.objects.create(code_role=Role.Code.ADMIN, description="Administrateur système")
        cls.role_employe = Role.objects.create(code_role=Role.Code.DEVELOPPEUR, description="Employé")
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
        self.assertEqual(compte.role.code_role, Role.Code.DEVELOPPEUR)
        self.assertTrue(compte.is_active)
        # Le mot de passe saisi fonctionne, mais jamais enregistré en clair.
        self.assertTrue(compte.has_usable_password())
        self.assertTrue(compte.check_password(MOT_DE_PASSE_INITIAL))
        self.assertNotEqual(compte.password, MOT_DE_PASSE_INITIAL)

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


    def test_refuse_confirmation_differente(self):
        form = CreationCompteForm(data=donnees(password2="AutreMotDePasse-2026!"))
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)
        self.assertEqual(Utilisateur.objects.filter(email="kadiata.ba@lag.example").count(), 0)

    def test_refuse_mot_de_passe_trop_court(self):
        form = CreationCompteForm(data=donnees(password1="court", password2="court"))
        self.assertFalse(form.is_valid())
        self.assertIn("password1", form.errors)

    def test_champs_obligatoires(self):
        form = CreationCompteForm(data={"first_name": " ", "last_name": "", "email": "", "role": ""})
        self.assertFalse(form.is_valid())
        self.assertEqual(
            set(form.errors),
            {"first_name", "last_name", "email", "role", "password1", "password2"},
        )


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
        self.assertContains(reponse, "Julien Zongo (Développeur)", status_code=403)
        self.assertContains(reponse, f"Adresse demandée : {self.url}", status_code=403)
        self.assertContains(reponse, "Aucune donnée n'a été modifiée.", status_code=403)

    def test_admin_voit_la_liste_et_le_formulaire(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "julien.zongo@lag.example")
        self.assertContains(reponse, "Nouvel utilisateur")
        self.assertContains(reponse, "1 administrateur · 0 gestionnaire · 1 développeur")

    def test_admin_cree_un_compte_qui_apparait_dans_la_liste(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, donnees(), follow=True)
        self.assertRedirects(reponse, self.url)
        self.assertContains(reponse, "Compte de Kadiata Ba créé.")
        self.assertContains(reponse, "kadiata.ba@lag.example")

    def test_admin_peut_creer_un_compte_avec_le_mot_de_passe_choisi(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, donnees(), follow=True)
        compte = Utilisateur.objects.get(email="kadiata.ba@lag.example")
        self.assertTrue(compte.check_password(MOT_DE_PASSE_INITIAL))
        self.assertNotContains(reponse, MOT_DE_PASSE_INITIAL)

    def test_mot_de_passe_jamais_reaffiche_apres_erreur(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, donnees(password2="AutreMotDePasse-2026!"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, MOT_DE_PASSE_INITIAL)
        self.assertContains(reponse, "Les mots de passe ne correspondent pas.")

    def test_admin_courriel_en_double_affiche_l_erreur_sans_creer(self):
        self.client.force_login(self.admin)
        avant = Utilisateur.objects.count()
        reponse = self.client.post(self.url, donnees(email="julien.zongo@lag.example"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Ce courriel est déjà utilisé par un autre compte.")
        self.assertContains(reponse, "Le compte n'a pas été créé.")
        self.assertEqual(Utilisateur.objects.count(), avant)


@override_settings(ROOT_URLCONF=__name__)
class DemandesDeCompteTests(BaseComptes):
    """Carte J2 du Sprint 3 : onglets Comptes et Demandes de l'administrateur (maquette v3, écrans 12, 13 et 17)."""

    def setUp(self):
        self.url = reverse("compte_creer")
        self.client.force_login(self.admin)

    def creer_demande(self):
        # Compte créé par l'inscription publique : inactif et jamais connecté.
        return Utilisateur.objects.create_user(
            "arda.guler@lag.example", MOT_DE_PASSE_TEST,
            first_name="Arda", last_name="Guler", role=self.role_employe, is_active=False,
            statut_demande=Utilisateur.StatutDemande.EN_ATTENTE,
        )

    def test_demande_absente_de_l_onglet_comptes(self):
        self.creer_demande()
        reponse = self.client.get(self.url)
        self.assertNotContains(reponse, "arda.guler@lag.example")
        # Pastille de l'onglet Utilisateurs dans la navigation.
        self.assertContains(reponse, "demandes de compte en attente")
        self.assertEqual(reponse.context["nombre_demandes"], 1)

    def test_onglet_demandes_affiche_la_demande(self):
        self.creer_demande()
        reponse = self.client.get(self.url, {"onglet": "demandes"})
        self.assertContains(reponse, "Demandes en attente")
        self.assertContains(reponse, "arda.guler@lag.example")
        self.assertContains(reponse, "Domaine @lag.example")
        self.assertContains(reponse, "Approuver et activer")

    def test_aucune_demande(self):
        reponse = self.client.get(self.url, {"onglet": "demandes"})
        self.assertContains(reponse, "Aucune demande en attente")

    def test_compte_desactive_reste_dans_les_comptes(self):
        # Un compte qui s'est déjà connecté puis a été désactivé n'est pas une demande.
        from django.utils import timezone
        ancien = self.creer_demande()
        ancien.last_login = timezone.now()
        ancien.statut_demande = Utilisateur.StatutDemande.APPROUVEE
        ancien.save()
        reponse = self.client.get(self.url)
        self.assertContains(reponse, "arda.guler@lag.example")
        self.assertEqual(reponse.context["nombre_demandes"], 0)


class LibelleRoleTests(TestCase):
    """Le code des développeurs s'affiche « Développeur », qu'il s'appelle EMPLOYE ou DEVELOPPEUR."""

    def test_libelles(self):
        from comptes.templatetags.roles import libelle_role
        self.assertEqual(libelle_role("ADMIN"), "Administrateur")
        self.assertEqual(libelle_role("GESTIONNAIRE"), "Gestionnaire")
        self.assertEqual(libelle_role("EMPLOYE"), "Développeur")
        self.assertEqual(libelle_role("DEVELOPPEUR"), "Développeur")


class DatesTests(TestCase):
    """Carte J3 : le premier jour du mois s'écrit « 1er »."""

    def test_premier_du_mois(self):
        from comptes.templatetags.dates import premier
        self.assertEqual(premier("1 septembre 2025"), "1er septembre 2025")
        self.assertEqual(premier("11 septembre 2025"), "11 septembre 2025")
        self.assertEqual(premier("21 septembre 2025"), "21 septembre 2025")
        self.assertEqual(premier(""), "")


class ConnexionTests(TestCase):
    """Carte A2 : US-59 (connexion) et US-61 (déconnexion)."""

    @classmethod
    def setUpTestData(cls):
        role_employe = Role.objects.create(code_role=Role.Code.DEVELOPPEUR)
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

class Sprint3Y3Tests(TestCase):
    """Parcours Y3 : inscription, activation/refus et contrôle des accès."""

    MOT_DE_PASSE = "CompteTest-Sprint3-2026!"
    COURRIEL = "test.y3@lag.example"

    @classmethod
    def setUpTestData(cls):
        cls.role_admin = Role.objects.create(code_role=Role.Code.ADMIN)
        cls.role_gestionnaire = Role.objects.create(code_role=Role.Code.GESTIONNAIRE)
        cls.role_developpeur = Role.objects.create(code_role=Role.Code.DEVELOPPEUR)
        cls.admin = Utilisateur.objects.create_user(
            "admin.y3@lag.example", cls.MOT_DE_PASSE,
            first_name="Admin", last_name="Test", role=cls.role_admin,
        )
        cls.developpeur = Utilisateur.objects.create_user(
            "dev.y3@lag.example", cls.MOT_DE_PASSE,
            first_name="Dev", last_name="Test", role=cls.role_developpeur,
        )

    def inscrire(self, courriel=None, confirmation=None):
        return self.client.post(reverse("inscription"), {
            "first_name": "Camille",
            "last_name": "Exemple",
            "email": courriel or self.COURRIEL,
            "password1": self.MOT_DE_PASSE,
            "password2": confirmation or self.MOT_DE_PASSE,
        })

    def demande(self):
        self.inscrire()
        return Utilisateur.objects.get(email=self.COURRIEL)

    def test_inscription_cree_compte_inactif_en_attente(self):
        reponse = self.inscrire()
        self.assertEqual(reponse.status_code, 200)
        compte = Utilisateur.objects.get(email=self.COURRIEL)
        self.assertFalse(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.EN_ATTENTE)
        self.assertEqual(compte.role.code_role, Role.Code.DEVELOPPEUR)
        self.assertTrue(compte.check_password(self.MOT_DE_PASSE))

    def test_inscription_refuse_courriel_existant(self):
        self.inscrire()
        reponse = self.inscrire(courriel="TEST.Y3@lag.example")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("email", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.filter(email__iexact=self.COURRIEL).count(), 1)

    def test_inscription_refuse_confirmation_incorrecte(self):
        reponse = self.inscrire(confirmation="Autre-Mot-de-passe-2026!")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("password2", reponse.context["form"].errors)
        self.assertFalse(Utilisateur.objects.filter(email=self.COURRIEL).exists())

    def test_compte_en_attente_ne_peut_pas_se_connecter(self):
        self.demande()
        reponse = self.client.post(reverse("connexion"), {
            "username": self.COURRIEL,
            "password": self.MOT_DE_PASSE,
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_administrateur_voit_demande(self):
        self.demande()
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse("compte_creer"), {"onglet": "demandes"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, self.COURRIEL)
        self.assertEqual(reponse.context["nombre_demandes"], 1)

    def test_approbation_active_et_permet_connexion_gestionnaire(self):
        compte = self.demande()
        self.client.force_login(self.admin)
        reponse = self.client.post(reverse("demande_approuver", args=[compte.pk]), {
            "role": Role.Code.GESTIONNAIRE,
        })
        self.assertRedirects(reponse, reverse("compte_creer"))
        compte.refresh_from_db()
        self.assertTrue(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.APPROUVEE)
        self.assertEqual(compte.role.code_role, Role.Code.GESTIONNAIRE)
        self.client.logout()
        self.assertTrue(self.client.login(username=self.COURRIEL, password=self.MOT_DE_PASSE))
        self.assertRedirects(self.client.get(reverse("accueil")), reverse("tableau_de_bord"), fetch_redirect_response=False)

    def test_approbation_peut_attribuer_role_admin_ou_developpeur(self):
        self.client.force_login(self.admin)
        for i, code in enumerate((Role.Code.ADMIN, Role.Code.DEVELOPPEUR)):
            with self.subTest(role=code):
                compte = Utilisateur.objects.create_user(
                    f"demande{i}@lag.example", self.MOT_DE_PASSE,
                    first_name="Camille", last_name="Exemple",
                    role=self.role_developpeur, is_active=False,
                    statut_demande=Utilisateur.StatutDemande.EN_ATTENTE,
                )
                reponse = self.client.post(reverse("demande_approuver", args=[compte.pk]), {"role": code})
                self.assertEqual(reponse.status_code, 302)
                compte.refresh_from_db()
                self.assertTrue(compte.is_active)
                self.assertEqual(compte.role.code_role, code)
                self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.APPROUVEE)

    def test_refus_garde_compte_inactif_et_retire_demande(self):
        compte = self.demande()
        self.client.force_login(self.admin)
        reponse = self.client.post(reverse("demande_refuser", args=[compte.pk]))
        self.assertRedirects(reponse, reverse("compte_creer"))
        compte.refresh_from_db()
        self.assertFalse(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.REFUSEE)
        reponse = self.client.get(reverse("compte_creer"), {"onglet": "demandes"})
        self.assertEqual(reponse.context["nombre_demandes"], 0)
        self.client.logout()
        self.assertFalse(self.client.login(username=self.COURRIEL, password=self.MOT_DE_PASSE))

    def test_developpeur_ne_peut_pas_approuver(self):
        compte = self.demande()
        self.client.force_login(self.developpeur)
        reponse = self.client.post(reverse("demande_approuver", args=[compte.pk]), {"role": Role.Code.GESTIONNAIRE})
        self.assertEqual(reponse.status_code, 403)
        compte.refresh_from_db()
        self.assertFalse(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.EN_ATTENTE)

    def test_developpeur_ne_peut_pas_refuser(self):
        compte = self.demande()
        self.client.force_login(self.developpeur)
        reponse = self.client.post(reverse("demande_refuser", args=[compte.pk]))
        self.assertEqual(reponse.status_code, 403)
        compte.refresh_from_db()
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.EN_ATTENTE)

    def test_actions_refusent_requetes_get(self):
        compte = self.demande()
        self.client.force_login(self.admin)
        for route in ("demande_approuver", "demande_refuser"):
            with self.subTest(route=route):
                reponse = self.client.get(reverse(route, args=[compte.pk]))
                self.assertEqual(reponse.status_code, 405)
        compte.refresh_from_db()
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.EN_ATTENTE)

    def test_demande_deja_traitee_ne_peut_pas_etre_refusee(self):
        compte = self.demande()
        self.client.force_login(self.admin)
        self.client.post(reverse("demande_approuver", args=[compte.pk]), {"role": Role.Code.GESTIONNAIRE})
        reponse = self.client.post(reverse("demande_refuser", args=[compte.pk]))
        self.assertRedirects(reponse, reverse("compte_creer"))
        compte.refresh_from_db()
        self.assertTrue(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.APPROUVEE)

    def test_role_invalide_ne_modifie_pas_demande(self):
        compte = self.demande()
        self.client.force_login(self.admin)
        reponse = self.client.post(reverse("demande_approuver", args=[compte.pk]), {"role": "INCONNU"})
        self.assertRedirects(reponse, reverse("compte_creer"))
        compte.refresh_from_db()
        self.assertFalse(compte.is_active)
        self.assertEqual(compte.statut_demande, Utilisateur.StatutDemande.EN_ATTENTE)
