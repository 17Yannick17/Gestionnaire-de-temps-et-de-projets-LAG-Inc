
from datetime import date
from decimal import Decimal

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.test import TestCase

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .models import Projet, Tache, Affectation
from .services import (
    creer_tache,
    changer_statut,
    affecter,
    retirer,
    arbre_du_projet,
)


class ServicesTachesTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        """
        Prépare les utilisateurs et projets de test.
        """

        role_admin = Role.objects.get(
            code_role=Role.Code.ADMIN
        )
        role_gestionnaire = Role.objects.get(
            code_role=Role.Code.GESTIONNAIRE
        )
        role_dev = Role.objects.get(
            code_role=Role.Code.DEVELOPPEUR
        )

        def utilisateur(email, role, actif=True):
            return Utilisateur.objects.create_user(
                email=email,
                password="MotDePasseTest123!",
                first_name="Utilisateur",
                last_name="Test",
                role=role,
                is_active=actif,
            )

        cls.admin = utilisateur(
            "admin-y3@example.com", role_admin
        )
        cls.gestionnaire = utilisateur(
            "gestionnaire-y3@example.com",
            role_gestionnaire
        )
        cls.autre_gestionnaire = utilisateur(
            "autre-y3@example.com",
            role_gestionnaire
        )
        cls.dev = utilisateur(
            "dev-y3@example.com", role_dev
        )
        cls.dev_inactif = utilisateur(
            "inactif-y3@example.com",
            role_dev,
            actif=False
        )

        cls.projet = Projet.objects.create(
            code_projet="Y3-P01",
            titre="Projet de test",
            gestionnaire=cls.gestionnaire
        )

        cls.autre_projet = Projet.objects.create(
            code_projet="Y3-P02",
            titre="Autre projet",
            gestionnaire=cls.autre_gestionnaire
        )

    def creer(self, **options):
        return creer_tache(
            acteur=self.gestionnaire,
            projet=self.projet,
            nom_tache="Tâche de test",
            **options
        )

    # TEST 1 : Création d'une tâche

    def test_creation_tache(self):
        tache = self.creer(
            heures_estimees=Decimal("5.50")
        )

        self.assertEqual(
            tache.statut_tache,
            Tache.Statut.EN_ATTENTE
        )
        self.assertEqual(tache.projet, self.projet)
        self.assertEqual(
            tache.heures_estimees,
            Decimal("5.50")
        )
        self.assertTrue(
            Tache.objects.filter(pk=tache.pk).exists()
        )

    # TEST 2 : Sous-tâches

    def test_creation_sous_tache(self):
        parent = self.creer()

        enfant = self.creer(parent=parent)

        self.assertEqual(
            enfant.tache_parente,
            parent
        )

        parent_externe = Tache.objects.create(
            projet=self.autre_projet,
            nom_tache="Tâche externe"
        )

        with self.assertRaises(ValidationError):
            self.creer(parent=parent_externe)

    # TEST 3 : Permissions

    def test_permissions_creation(self):
        with self.assertRaises(PermissionDenied):
            creer_tache(
                acteur=self.dev,
                projet=self.projet,
                nom_tache="Interdite"
            )

        with self.assertRaises(PermissionDenied):
            creer_tache(
                acteur=self.autre_gestionnaire,
                projet=self.projet,
                nom_tache="Interdite"
            )

        tache = creer_tache(
            acteur=self.admin,
            projet=self.projet,
            nom_tache="Créée par admin"
        )

        self.assertIsNotNone(tache.pk)

    # TEST 4 : Changement de statut

    def test_changement_statut(self):
        tache = self.creer()

        changer_statut(
            acteur=self.gestionnaire,
            tache=tache,
            nouveau_statut=Tache.Statut.ACTIVE
        )

        tache.refresh_from_db()

        self.assertEqual(
            tache.statut_tache,
            Tache.Statut.ACTIVE
        )

        with self.assertRaises(ValidationError):
            changer_statut(
                acteur=self.gestionnaire,
                tache=tache,
                nouveau_statut="STATUT_INCONNU"
            )

        with self.assertRaises(PermissionDenied):
            changer_statut(
                acteur=self.dev,
                tache=tache,
                nouveau_statut=Tache.Statut.TERMINEE
            )

    # TEST 5 : Affectation et retrait

    def test_affectation_et_retrait(self):
        tache = self.creer()

        affectation = affecter(
            acteur=self.gestionnaire,
            tache=tache,
            developpeur=self.dev
        )

        self.assertTrue(affectation.est_active)

        # Affecter une seconde fois ne crée pas de doublon
        affecter(
            acteur=self.gestionnaire,
            tache=tache,
            developpeur=self.dev
        )

        self.assertEqual(
            Affectation.objects.filter(
                tache=tache,
                utilisateur=self.dev
            ).count(),
            1
        )

        # Retirer le développeur
        retirer(
            acteur=self.gestionnaire,
            tache=tache,
            developpeur=self.dev
        )

        affectation.refresh_from_db()
        self.assertFalse(affectation.est_active)

        # Le réaffecter
        affecter(
            acteur=self.gestionnaire,
            tache=tache,
            developpeur=self.dev
        )

        affectation.refresh_from_db()
        self.assertTrue(affectation.est_active)

    # TEST 6 : Affectations non autorisées

    def test_affectations_interdites(self):
        tache = self.creer()

        with self.assertRaises(ValidationError):
            affecter(
                acteur=self.gestionnaire,
                tache=tache,
                developpeur=self.dev_inactif
            )

        with self.assertRaises(ValidationError):
            affecter(
                acteur=self.gestionnaire,
                tache=tache,
                developpeur=self.gestionnaire
            )

        with self.assertRaises(PermissionDenied):
            affecter(
                acteur=self.autre_gestionnaire,
                tache=tache,
                developpeur=self.dev
            )

        with self.assertRaises(ValidationError):
            retirer(
                acteur=self.gestionnaire,
                tache=tache,
                developpeur=self.dev
            )

    # TEST 6 bis (carte A2) : statut initial et tâche terminée

    def test_statut_initial_choisi(self):
        tache = self.creer(statut_tache=Tache.Statut.ACTIVE)

        self.assertEqual(tache.statut_tache, Tache.Statut.ACTIVE)

        with self.assertRaises(ValidationError):
            self.creer(statut_tache="FINIE")

    def test_tache_terminee_sans_nouvelle_affectation(self):
        tache = self.creer(statut_tache=Tache.Statut.TERMINEE)

        with self.assertRaises(ValidationError):
            affecter(
                acteur=self.gestionnaire,
                tache=tache,
                developpeur=self.dev
            )

        self.assertFalse(
            Affectation.objects.filter(tache=tache).exists()
        )

    # TEST 7 : Arborescence et heures

    def test_arborescence_sans_double_comptage(self):
        parent = self.creer()
        enfant = self.creer(parent=parent)
        petit_enfant = self.creer(parent=enfant)
        autre = self.creer()

        taches = [parent, enfant, petit_enfant, autre]
        heures = ["1", "2", "3", "4"]

        feuille = FeuilleTemps.objects.create(
            employe=self.dev,
            projet=self.projet,
            annee=2026,
            semaine_numero=47
        )

        for tache, nombre_heures in zip(taches, heures):
            affecter(
                acteur=self.gestionnaire,
                tache=tache,
                developpeur=self.dev
            )

            SaisieTemps.objects.create(
                feuille=feuille,
                tache=tache,
                date_saisie=date(2026, 11, 16),
                heures_travaillees=Decimal(nombre_heures)
            )

        racines, total = arbre_du_projet(self.projet)

        # Total réel : 1 + 2 + 3 + 4 = 10
        self.assertEqual(total, Decimal("10"))

        noeud_parent = next(
            n for n in racines
            if n.tache.pk == parent.pk
        )

        # Parent : 1 + 2 + 3 = 6 heures
        self.assertEqual(
            noeud_parent.heures_saisies,
            Decimal("6")
        )

        # Enfant : 2 + 3 = 5 heures
        self.assertEqual(
            noeud_parent.enfants[0].heures_saisies,
            Decimal("5")
        )

        self.assertEqual(
            noeud_parent.enfants[0].enfants[0].niveau,
            2
        )
