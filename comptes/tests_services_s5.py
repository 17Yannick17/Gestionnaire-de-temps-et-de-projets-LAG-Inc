
from django.contrib.auth import SESSION_KEY
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.test import Client, TestCase
from django.utils import timezone

from projets.models import Affectation, Projet, Tache
from temps.models import FeuilleTemps

from .models import Role, Utilisateur
from .services import (
    modifier_compte,
    changer_role,
    changer_activation,
    reinitialiser_mot_de_passe,
    supprimer_compte,
    compte_a_des_donnees,
)


class ServicesComptesS5Tests(TestCase):

    @classmethod
    def setUpTestData(cls):

        def creer(email, code, **kwargs):
            return Utilisateur.objects.create_user(
                email=email,
                password="Test!2026-Securise",
                first_name="Jean",
                last_name="Test",
                role=Role.objects.get(code_role=code),
                **kwargs,
            )

        cls.admin = creer(
            "admin@example.com",
            Role.Code.ADMIN,
        )

        cls.dev = creer(
            "dev@example.com",
            Role.Code.DEVELOPPEUR,
        )

        cls.gestionnaire = creer(
            "gest@example.com",
            Role.Code.GESTIONNAIRE,
        )

        cls.projet = Projet.objects.create(
            code_projet="S5-P01",
            titre="Projet test",
            gestionnaire=cls.gestionnaire,
        )

    def _modifier(
        self,
        acteur=None,
        cible=None,
        email="nouveau@example.com"
    ):
        return modifier_compte(
            acteur=acteur or self.admin,
            cible=cible or self.dev,
            first_name=" Alice ",
            last_name=" Martin ",
            email=email,
        )

    def _feuille(self, **kwargs):
        return FeuilleTemps.objects.create(
            employe=self.dev,
            projet=self.projet,
            annee=2026,
            semaine_numero=48,
            **kwargs,
        )

    # Modification des informations personnelles

    def test_modifier_compte(self):

        self._modifier(
            email=" NOUVEAU@EXAMPLE.COM "
        )

        self.dev.refresh_from_db()

        self.assertEqual(self.dev.first_name, "Alice")
        self.assertEqual(self.dev.last_name, "Martin")
        self.assertEqual(
            self.dev.email,
            "nouveau@example.com",
        )

    def test_courriel_deja_utilise(self):

        with self.assertRaises(ValidationError):
            self._modifier(email="ADMIN@EXAMPLE.COM")

        self.dev.refresh_from_db()

        self.assertEqual(
            self.dev.email,
            "dev@example.com",
        )

    def test_courriel_invalide(self):

        with self.assertRaises(ValidationError):
            self._modifier(email="invalide")

    def test_courriel_inchange(self):

        self._modifier(email=self.dev.email)

    # Permissions

    def test_non_admin_refuse(self):

        actions = [
            lambda: self._modifier(
                acteur=self.gestionnaire
            ),
            lambda: changer_role(
                acteur=self.dev,
                cible=self.gestionnaire,
                nouveau_role=Role.Code.ADMIN,
            ),
            lambda: changer_activation(
                acteur=self.dev,
                cible=self.gestionnaire,
                actif=False,
            ),
            lambda: reinitialiser_mot_de_passe(
                acteur=self.dev,
                cible=self.gestionnaire,
                mot_de_passe="Secret!2026-LAG",
            ),
            lambda: supprimer_compte(
                acteur=self.dev,
                cible=self.gestionnaire,
            ),
        ]

        for action in actions:
            with self.subTest(action=action):
                with self.assertRaises(PermissionDenied):
                    action()

    def test_admin_inactif_refuse_meme_avec_objet_ancien(self):

        Utilisateur.objects.filter(
            pk=self.admin.pk
        ).update(is_active=False)

        with self.assertRaises(PermissionDenied):
            self._modifier()

    def test_compte_non_approuve_refuse(self):

        Utilisateur.objects.filter(
            pk=self.dev.pk
        ).update(
            is_active=False,
            statut_demande=(
                Utilisateur.StatutDemande.EN_ATTENTE
            ),
        )

        with self.assertRaises(ValidationError):
            changer_activation(
                acteur=self.admin,
                cible=self.dev,
                actif=True,
            )

    def test_protection_propre_compte(self):

        actions = [
            lambda: changer_role(
                acteur=self.admin,
                cible=self.admin,
                nouveau_role=Role.Code.DEVELOPPEUR,
            ),
            lambda: changer_activation(
                acteur=self.admin,
                cible=self.admin,
                actif=False,
            ),
            lambda: supprimer_compte(
                acteur=self.admin,
                cible=self.admin,
            ),
        ]

        for action in actions:
            with self.subTest(action=action):
                with self.assertRaises(ValidationError):
                    action()

    # Changement de rôle

    def test_changer_role(self):

        changer_role(
            acteur=self.admin,
            cible=self.dev,
            nouveau_role=Role.Code.GESTIONNAIRE,
        )

        self.dev.refresh_from_db()

        self.assertEqual(
            self.dev.role.code_role,
            Role.Code.GESTIONNAIRE,
        )

    def test_role_invalide(self):

        with self.assertRaises(ValidationError):
            changer_role(
                acteur=self.admin,
                cible=self.dev,
                nouveau_role="AUTRE",
            )

    def test_ancien_superutilisateur_perd_privileges(self):

        autre = Utilisateur.objects.create_superuser(
            email="autre@example.com",
            password="Test!2026-Securise",
            first_name="Autre",
            last_name="Admin",
        )

        changer_role(
            acteur=self.admin,
            cible=autre,
            nouveau_role=Role.Code.DEVELOPPEUR,
        )

        autre.refresh_from_db()

        self.assertFalse(autre.is_superuser)
        self.assertFalse(autre.is_staff)

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_role_refuse_si_projet_gere(self):

        with self.assertRaises(ValidationError):
            changer_role(
                acteur=self.admin,
                cible=self.gestionnaire,
                nouveau_role=Role.Code.DEVELOPPEUR,
            )

    def test_role_refuse_si_feuille_non_approuvee(self):

        self._feuille()

        with self.assertRaises(ValidationError):
            changer_role(
                acteur=self.admin,
                cible=self.dev,
                nouveau_role=Role.Code.GESTIONNAIRE,
            )

    def test_role_autorise_si_feuille_approuvee(self):

        feuille = self._feuille(
            statut=FeuilleTemps.Statut.APPROUVEE,
            approbateur=self.gestionnaire,
            date_decision=timezone.now(),
        )

        changer_role(
            acteur=self.admin,
            cible=self.dev,
            nouveau_role=Role.Code.GESTIONNAIRE,
        )

        self.dev.refresh_from_db()

        self.assertEqual(
            self.dev.role.code_role,
            Role.Code.GESTIONNAIRE,
        )

        self.assertTrue(
            FeuilleTemps.objects.filter(
                pk=feuille.pk
            ).exists()
        )

    # Activation et désactivation

    def test_desactivation_reactivation_et_sessions(self):

        feuille = self._feuille(
            statut=FeuilleTemps.Statut.SOUMISE
        )

        tache = Tache.objects.create(
            projet=self.projet,
            nom_tache="Test",
        )

        affectation = Affectation.objects.create(
            tache=tache,
            utilisateur=self.dev,
        )

        navigateur = Client()
        navigateur.force_login(self.dev)

        changer_activation(
            acteur=self.admin,
            cible=self.dev,
            actif=False,
        )

        self.dev.refresh_from_db()

        self.assertFalse(self.dev.is_active)

        self.assertEqual(
            self.dev.statut_demande,
            Utilisateur.StatutDemande.APPROUVEE,
        )

        self.assertTrue(
            Affectation.objects.filter(
                pk=affectation.pk,
                est_active=True,
            ).exists()
        )

        self.assertTrue(
            FeuilleTemps.objects.filter(
                pk=feuille.pk,
                statut=FeuilleTemps.Statut.SOUMISE,
            ).exists()
        )

        changer_activation(
            acteur=self.admin,
            cible=self.dev,
            actif=True,
        )

        self.dev.refresh_from_db()

        self.assertTrue(self.dev.is_active)

        self.assertNotIn(
            SESSION_KEY,
            navigateur.session,
        )

    # Réinitialisation du mot de passe

    def test_reinitialiser_mot_de_passe(self):

        navigateur = Client()
        navigateur.force_login(self.dev)

        reinitialiser_mot_de_passe(
            acteur=self.admin,
            cible=self.dev,
            mot_de_passe="Secret!2026-LAG",
        )

        self.dev.refresh_from_db()

        self.assertTrue(
            self.dev.check_password("Secret!2026-LAG")
        )

        self.assertFalse(
            self.dev.check_password("Test!2026-Securise")
        )

        self.assertNotIn(
            SESSION_KEY,
            navigateur.session,
        )

    def test_mot_de_passe_faible_refuse(self):

        with self.assertRaises(ValidationError):
            reinitialiser_mot_de_passe(
                acteur=self.admin,
                cible=self.dev,
                mot_de_passe="123",
            )

    # Suppression des comptes

    def test_supprimer_compte_sans_donnees(self):

        pk = self.dev.pk

        self.assertFalse(
            compte_a_des_donnees(self.dev)
        )

        supprimer_compte(
            acteur=self.admin,
            cible=self.dev,
        )

        self.assertFalse(
            Utilisateur.objects.filter(pk=pk).exists()
        )

    def test_suppression_refusee_si_projet(self):

        with self.assertRaises(ValidationError):
            supprimer_compte(
                acteur=self.admin,
                cible=self.gestionnaire,
            )

    def test_suppression_refusee_si_affectation_meme_inactive(self):

        tache = Tache.objects.create(
            projet=self.projet,
            nom_tache="Test",
        )

        Affectation.objects.create(
            tache=tache,
            utilisateur=self.dev,
            est_active=False,
        )

        with self.assertRaises(ValidationError):
            supprimer_compte(
                acteur=self.admin,
                cible=self.dev,
            )

    def test_suppression_refusee_si_feuille(self):

        self._feuille()

        with self.assertRaises(ValidationError):
            supprimer_compte(
                acteur=self.admin,
                cible=self.dev,
            )

    def test_suppression_refusee_si_approbation(self):

        autre = Utilisateur.objects.create_user(
            email="admin2@example.com",
            password="Test!2026-Securise",
            first_name="Autre",
            last_name="Admin",
            role=Role.objects.get(
                code_role=Role.Code.ADMIN
            ),
        )

        self._feuille(
            statut=FeuilleTemps.Statut.APPROUVEE,
            approbateur=autre,
            date_decision=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            supprimer_compte(
                acteur=self.admin,
                cible=autre,
            )
