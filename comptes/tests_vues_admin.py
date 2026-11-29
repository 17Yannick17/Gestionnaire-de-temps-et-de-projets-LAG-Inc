"""
Tests de la carte A2 (Sprint 5) : gestion des comptes par l'administrateur, branchée sur comptes/services.py (Y1).
Modifier (écran 19), lien de réinitialisation (écrans 20, 45, 46), supprimer (écrans 21, 22), rôle et activation (écran 12).
Les droits d'accès sont testés par la carte A1 (comptes/tests_acces_admin.py).
"""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from projets.models import Affectation, Projet, Tache
from temps.models import FeuilleTemps, SaisieTemps

from . import services
from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-S5-A2"
NOUVEAU_MOT_DE_PASSE = "lagon-tropical-2026"


def creer(courriel, code, prenom, nom):
    compte = Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom,
                                             role=Role.objects.get(code_role=code))
    compte.statut_demande = Utilisateur.StatutDemande.APPROUVEE
    compte.save()
    return compte


class VuesAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = creer("ada@lag.example", Role.Code.ADMIN, "Ada", "Admin")
        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina", "Tremblay")   # gère un projet
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE, "Paul", "Roy")        # ne gère rien
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR, "Marie", "Côté")     # a des heures
        cls.leo = creer("leo@lag.example", Role.Code.DEVELOPPEUR, "Léo", "Bouchard")       # aucune donnée

        projet = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)
        tache = Tache.objects.create(projet=projet, nom_tache="Conception", statut_tache=Tache.Statut.ACTIVE)
        Affectation.objects.create(tache=tache, utilisateur=cls.marie)
        feuille = FeuilleTemps.objects.create(employe=cls.marie, projet=projet, annee=2026, semaine_numero=47)
        SaisieTemps.objects.create(feuille=feuille, tache=tache, date_saisie=date(2026, 11, 16), heures_travaillees=7.5)
        FeuilleTemps.objects.filter(pk=feuille.pk).update(
            statut=FeuilleTemps.Statut.APPROUVEE, approbateur=cls.gina, date_decision=timezone.now())

    def setUp(self):
        self.client.force_login(self.admin)

    def url(self, nom, compte):
        return reverse(nom, args=[compte.pk])

    def messages(self, reponse):
        return [str(m) for m in reponse.context["messages"]]

    # ---- Écran 19 · Modifier un compte (US-54) ----

    def test_fenetre_preremplie(self):
        form = self.client.get(self.url("compte_modifier", self.leo)).context["form"]
        self.assertEqual((form["first_name"].value(), form["email"].value()), ("Léo", "leo@lag.example"))

    def test_modifier_un_compte(self):
        reponse = self.client.post(self.url("compte_modifier", self.leo),
                                   {"first_name": "Léon", "last_name": "Bouchard", "email": "Leon@LAG.example"}, follow=True)
        self.assertRedirects(reponse, reverse("compte_creer"))
        self.leo.refresh_from_db()
        self.assertEqual((self.leo.first_name, self.leo.email), ("Léon", "leon@lag.example"))
        self.assertIn("Compte de Léon Bouchard modifié.", self.messages(reponse))

    def test_courriel_deja_utilise(self):
        reponse = self.client.post(self.url("compte_modifier", self.leo),
                                   {"first_name": "Léon", "last_name": "Bouchard", "email": "MARIE@lag.example"})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Ce courriel est déjà utilisé par un autre compte.", reponse.context["form"].errors["email"])
        self.leo.refresh_from_db()
        self.assertEqual(self.leo.email, "leo@lag.example")
        self.assertEqual(reponse.context["cible"].first_name, "Léo")  # l'en-tête garde le nom enregistré

    def test_champs_obligatoires(self):
        reponse = self.client.post(self.url("compte_modifier", self.leo), {"first_name": "", "last_name": "", "email": "x"})
        erreurs = reponse.context["form"].errors
        self.assertEqual(erreurs["first_name"], ["Indiquez le prénom."])
        self.assertEqual(erreurs["email"], ["Entrez une adresse courriel valide."])

    # ---- Écran 12 · Rôle (US-64) ----

    def test_changer_le_role(self):
        reponse = self.client.post(self.url("compte_role", self.leo), {"role": "GESTIONNAIRE"}, follow=True)
        self.leo.refresh_from_db()
        self.assertEqual(self.leo.role.code_role, Role.Code.GESTIONNAIRE)
        self.assertIn("Rôle de Léo Bouchard : Gestionnaire.", self.messages(reponse))

    def test_roles_refuses(self):
        cas = [
            (self.gina, "DEVELOPPEUR", "Transférez d'abord les projets gérés par ce compte."),
            (self.admin, "GESTIONNAIRE", "Vous ne pouvez pas effectuer cette action sur votre propre compte."),
            (self.leo, "PATRON", "Veuillez choisir un rôle valide."),
        ]
        for compte, role, message in cas:
            with self.subTest(compte=compte.email):
                reponse = self.client.post(self.url("compte_role", compte), {"role": role}, follow=True)
                self.assertIn(message, self.messages(reponse))
                ancien = compte.role.code_role
                compte.refresh_from_db()
                self.assertEqual(compte.role.code_role, ancien)

    # ---- Écran 12 · Activer / Désactiver (US-55, US-56) ----

    def test_desactiver_puis_reactiver(self):
        url = self.url("compte_activer", self.marie)
        reponse = self.client.post(url, follow=True)
        self.marie.refresh_from_db()
        self.assertFalse(self.marie.is_active)
        self.assertTrue(SaisieTemps.objects.filter(feuille__employe=self.marie).exists())  # données conservées
        self.assertIn("Compte de Marie Côté désactivé : la personne ne peut plus se connecter, ses données sont conservées.",
                      self.messages(reponse))
        self.client.post(url)
        self.marie.refresh_from_db()
        self.assertTrue(self.marie.is_active)

    def test_desactivations_refusees(self):
        cas = [(self.gina, "Transférez d'abord les projets gérés par ce compte."),
               (self.admin, "Vous ne pouvez pas effectuer cette action sur votre propre compte.")]
        for compte, message in cas:
            with self.subTest(compte=compte.email):
                reponse = self.client.post(self.url("compte_activer", compte), follow=True)
                self.assertIn(message, self.messages(reponse))
                compte.refresh_from_db()
                self.assertTrue(compte.is_active)

    # ---- Écrans 20, 45 et 46 · Lien de réinitialisation (US-57, D2) ----

    def test_confirmation_sans_lien(self):
        reponse = self.client.get(self.url("compte_mot_de_passe", self.leo))
        self.assertNotIn("lien_reinitialisation", reponse.context)

    def test_lien_puis_nouveau_mot_de_passe(self):
        reponse = self.client.post(self.url("compte_mot_de_passe", self.leo))
        lien = reponse.context["lien_reinitialisation"]
        self.assertTrue(lien.startswith("http://testserver/comptes/reinitialiser/"))
        self.assertContains(reponse, lien)
        self.leo.refresh_from_db()
        self.assertFalse(self.leo.has_usable_password())  # l'ancien mot de passe ne marche plus
        self.assertNotIn(MOT_DE_PASSE_TEST, reponse.content.decode())

        personne = Client()
        page = personne.get(lien)                        # Django range le jeton en session et redirige
        self.assertEqual(page.status_code, 302)
        fin = personne.post(page.url, {"new_password1": NOUVEAU_MOT_DE_PASSE, "new_password2": NOUVEAU_MOT_DE_PASSE})
        self.assertRedirects(fin, reverse("password_reset_complete"))
        self.assertTrue(personne.login(username="leo@lag.example", password=NOUVEAU_MOT_DE_PASSE))
        self.assertFalse(personne.login(username="leo@lag.example", password=MOT_DE_PASSE_TEST))
        self.assertEqual(personne.get(lien).context["validlink"], False)  # le lien ne sert qu'une fois

    def test_reinitialisation_ferme_les_sessions(self):
        navigateur = Client()
        navigateur.force_login(self.leo)
        self.client.post(self.url("compte_mot_de_passe", self.leo))
        self.assertRedirects(navigateur.get(reverse("taches_liste")), f"{reverse('connexion')}?next={reverse('taches_liste')}",
                             fetch_redirect_response=False)

    # ---- Écrans 21 et 22 · Supprimer un compte (US-58) ----

    def test_ecran_21_compte_sans_donnees(self):
        contexte = self.client.get(self.url("compte_supprimer", self.leo)).context
        self.assertEqual(contexte["motif_refus"], "")
        self.assertEqual(contexte["liens"], {"heures_saisies": Decimal("0"), "taches_affectees": 0,
                                             "projets_geres": 0, "feuilles_approuvees": 0})
        self.assertTrue(contexte["peut_desactiver"])

    def test_ecran_22_compte_avec_donnees(self):
        contexte = self.client.get(self.url("compte_supprimer", self.marie)).context
        self.assertEqual(contexte["motif_refus"], "Ce compte a des données : désactivez-le plutôt.")
        self.assertEqual(contexte["liens"], {"heures_saisies": Decimal("7.5"), "taches_affectees": 1,
                                             "projets_geres": 0, "feuilles_approuvees": 1})
        self.assertTrue(contexte["peut_desactiver"])

    def test_ecran_22_gestionnaire_et_propre_compte(self):
        contexte = self.client.get(self.url("compte_supprimer", self.gina)).context
        self.assertEqual(contexte["liens"]["projets_geres"], 1)
        self.assertEqual(contexte["liens"]["feuilles_approuvees"], 1)  # celle qu'elle a approuvée
        self.assertFalse(contexte["peut_desactiver"])                  # elle gère encore un projet
        contexte = self.client.get(self.url("compte_supprimer", self.admin)).context
        self.assertEqual(contexte["motif_refus"], "Vous ne pouvez pas effectuer cette action sur votre propre compte.")
        self.assertFalse(contexte["peut_desactiver"])

    def test_supprimer_un_compte_sans_donnees(self):
        reponse = self.client.post(self.url("compte_supprimer", self.leo), follow=True)
        self.assertRedirects(reponse, reverse("compte_creer"))
        self.assertFalse(Utilisateur.objects.filter(pk=self.leo.pk).exists())
        self.assertIn("Compte de Léo Bouchard supprimé.", self.messages(reponse))

    def test_suppression_refusee_garde_le_compte(self):
        reponse = self.client.post(self.url("compte_supprimer", self.marie))
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "comptes/compte_supprimer.html")
        self.assertEqual(reponse.context["motif_refus"], "Ce compte a des données : désactivez-le plutôt.")
        self.assertTrue(Utilisateur.objects.filter(pk=self.marie.pk).exists())


class AjoutsServicesComptesTests(TestCase):
    """Ajouts de la carte A2 dans comptes/services.py (Y1), convenus avec Yannick."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = creer("ada@lag.example", Role.Code.ADMIN, "Ada", "Admin")
        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina", "Tremblay")
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE, "Paul", "Roy")
        Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)

    def test_gestionnaire_de_projets_non_desactivable(self):
        with self.assertRaisesMessage(services.ValidationError, "Transférez d'abord les projets gérés par ce compte."):
            services.changer_activation(acteur=self.admin, cible=self.gina, actif=False)
        services.changer_activation(acteur=self.admin, cible=self.paul, actif=False)  # sans projet : permis
        self.paul.refresh_from_db()
        self.assertFalse(self.paul.is_active)

    def test_preparer_reinitialisation(self):
        compte = services.preparer_reinitialisation(acteur=self.admin, cible=self.paul)
        self.assertFalse(compte.has_usable_password())
        with self.assertRaises(services.PermissionDenied):
            services.preparer_reinitialisation(acteur=self.gina, cible=self.paul)  # pas administratrice

    def test_motifs_de_refus_en_lecture_seule(self):
        self.assertEqual(services.motif_refus_suppression(acteur=self.admin, cible=self.paul), "")
        self.assertEqual(services.motif_refus_desactivation(acteur=self.admin, cible=self.paul), "")
        self.assertEqual(services.motif_refus_suppression(acteur=self.admin, cible=self.gina),
                         "Ce compte a des données : désactivez-le plutôt.")
        self.assertEqual(services.motif_refus_desactivation(acteur=self.admin, cible=self.gina),
                         "Transférez d'abord les projets gérés par ce compte.")
        self.gina.refresh_from_db()
        self.assertTrue(self.gina.is_active)


class ModelesDuCreateurTests(TestCase):
    """
    Carte A4 : un modèle créé par un gestionnaire ne bloque ni son changement de rôle ni sa désactivation
    (un modèle ne se transfère pas et personne n'y travaille). Il bloque toujours la suppression du compte (D5).
    """

    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code):
            return Utilisateur.objects.create_user(courriel, "motdepasse-test-S5-A4", first_name="Gina", last_name=code,
                                                   role=Role.objects.get(code_role=code))

        cls.admin = creer("admin@lag.example", Role.Code.ADMIN)
        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE)
        Projet.objects.create(code_projet="MOD-WEB", titre="Site web", gestionnaire=cls.gina, est_template=True)

    def test_desactiver_puis_changer_le_role(self):
        self.assertEqual(services.motif_refus_desactivation(acteur=self.admin, cible=self.gina), "")
        self.client.force_login(self.admin)
        self.assertTrue(self.client.get(reverse("compte_supprimer", args=[self.gina.pk])).context["peut_desactiver"])
        services.changer_activation(acteur=self.admin, cible=self.gina, actif=False)
        self.gina.refresh_from_db()
        self.assertFalse(self.gina.is_active)
        services.changer_activation(acteur=self.admin, cible=self.gina, actif=True)
        services.changer_role(acteur=self.admin, cible=self.gina, nouveau_role=Role.Code.DEVELOPPEUR)
        self.gina.refresh_from_db()
        self.assertEqual(self.gina.role.code_role, Role.Code.DEVELOPPEUR)

    def test_la_suppression_reste_refusee(self):
        self.assertEqual(services.motif_refus_suppression(acteur=self.admin, cible=self.gina),
                         "Ce compte a des données : désactivez-le plutôt.")

    def test_un_vrai_projet_bloque_toujours(self):
        Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=self.gina)
        message = "Transférez d'abord les projets gérés par ce compte."
        self.assertEqual(services.motif_refus_desactivation(acteur=self.admin, cible=self.gina), message)
        for action in (
            lambda: services.changer_activation(acteur=self.admin, cible=self.gina, actif=False),
            lambda: services.changer_role(acteur=self.admin, cible=self.gina, nouveau_role=Role.Code.DEVELOPPEUR),
        ):
            with self.assertRaisesMessage(ValidationError, message):
                action()
