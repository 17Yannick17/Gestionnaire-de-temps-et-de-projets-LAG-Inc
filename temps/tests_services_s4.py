
from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from comptes.models import Role, Utilisateur
from projets.models import Projet, Tache, Affectation
from .models import FeuilleTemps, SaisieTemps

from .services import (
    feuille_de_la_semaine,
    enregistrer_saisies,
    soumettre_semaine,
    approuver,
    refuser,
)


class ServicesTempsTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        """Préparer les données nécessaires aux tests."""

        def creer_utilisateur(email, code_role):
            role = Role.objects.get(code_role=code_role)

            return Utilisateur.objects.create_user(
                email=email,
                password="MotDePasseTest123!",
                first_name="Utilisateur",
                last_name="Test",
                role=role,
            )

        cls.gestionnaire = creer_utilisateur(
            "gestionnaire-temps@test.com",
            Role.Code.GESTIONNAIRE
        )

        cls.autre_gestionnaire = creer_utilisateur(
            "autre-gestionnaire-temps@test.com",
            Role.Code.GESTIONNAIRE
        )

        cls.admin = creer_utilisateur(
            "admin-temps@test.com",
            Role.Code.ADMIN
        )

        cls.dev = creer_utilisateur(
            "developpeur-temps@test.com",
            Role.Code.DEVELOPPEUR
        )

        cls.dev2 = creer_utilisateur(
            "developpeur2-temps@test.com",
            Role.Code.DEVELOPPEUR
        )

        cls.projet = Projet.objects.create(
            code_projet="Y3-T01",
            titre="Projet principal",
            gestionnaire=cls.gestionnaire
        )

        cls.autre_projet = Projet.objects.create(
            code_projet="Y3-T02",
            titre="Autre projet",
            gestionnaire=cls.autre_gestionnaire
        )

        cls.tache = Tache.objects.create(
            projet=cls.projet,
            nom_tache="Développement Backend"
        )

        cls.autre_tache = Tache.objects.create(
            projet=cls.autre_projet,
            nom_tache="Développement Frontend"
        )

        Affectation.objects.create(
            tache=cls.tache,
            utilisateur=cls.dev
        )

        Affectation.objects.create(
            tache=cls.autre_tache,
            utilisateur=cls.dev
        )

        cls.jour = date(2026, 11, 16)
        cls.annee, cls.semaine, _ = cls.jour.isocalendar()

    def case(self, tache=None, heures="3", jour=None):
        """Construire une saisie pour les tests."""
        return {
            "tache": tache or self.tache,
            "date": jour or self.jour,
            "heures": heures,
            "note": "Travail effectué"
        }

    def saisir(self, *cases):
        """Enregistrer les saisies du développeur."""
        return enregistrer_saisies(
            employe=self.dev,
            annee=self.annee,
            semaine=self.semaine,
            saisies=list(cases)
        )

    def soumettre(self):
        """Soumettre les feuilles du développeur."""
        return soumettre_semaine(
            employe=self.dev,
            annee=self.annee,
            semaine=self.semaine
        )

    # TEST 1 : Une seule feuille par semaine et projet

    def test_feuille_unique(self):
        f1 = feuille_de_la_semaine(
            employe=self.dev,
            projet=self.projet,
            annee=self.annee,
            semaine=self.semaine
        )

        f2 = feuille_de_la_semaine(
            employe=self.dev,
            projet=self.projet,
            annee=self.annee,
            semaine=self.semaine
        )

        self.assertEqual(f1.pk, f2.pk)
        self.assertEqual(
            f1.statut,
            FeuilleTemps.Statut.BROUILLON
        )
        self.assertEqual(FeuilleTemps.objects.count(), 1)

    # TEST 2 : Permissions d'accès

    def test_permissions_feuille(self):
        with self.assertRaises(PermissionDenied):
            feuille_de_la_semaine(
                employe=self.dev2,
                projet=self.projet,
                annee=self.annee,
                semaine=self.semaine
            )

        with self.assertRaises(PermissionDenied):
            feuille_de_la_semaine(
                employe=self.gestionnaire,
                projet=self.projet,
                annee=self.annee,
                semaine=self.semaine
            )

    # TEST 3 : Création et modification des heures

    def test_saisie_et_modification(self):
        self.saisir(self.case(heures="3"))

        self.saisir(self.case(heures="4.5"))

        saisie = SaisieTemps.objects.get()

        self.assertEqual(
            saisie.heures_travaillees,
            Decimal("4.50")
        )

        self.assertEqual(SaisieTemps.objects.count(), 1)

    # TEST 4 : Suppression d'une saisie

    def test_suppression_saisie(self):
        self.saisir(self.case(heures="3"))

        self.saisir(self.case(heures=""))

        self.assertEqual(SaisieTemps.objects.count(), 0)

    # TEST 5 : Valeurs invalides

    def test_heures_invalides(self):
        valeurs = ["0", "-1", "24.01", "3.789", "abc", "NaN"]

        for valeur in valeurs:
            with self.subTest(valeur=valeur):
                with self.assertRaises(ValidationError):
                    self.saisir(self.case(heures=valeur))

        self.assertEqual(SaisieTemps.objects.count(), 0)

    # TEST 6 : Maximum 24 heures tous projets confondus

    def test_limite_24_heures(self):
        self.saisir(self.case(heures="15"))

        with self.assertRaises(ValidationError):
            self.saisir(
                self.case(
                    tache=self.autre_tache,
                    heures="10"
                )
            )

        self.assertEqual(SaisieTemps.objects.count(), 1)

        # 15 h + 9 h = 24 h : autorisé
        self.saisir(
            self.case(
                tache=self.autre_tache,
                heures="9"
            )
        )

        self.assertEqual(SaisieTemps.objects.count(), 2)

    # TEST 7 : Atomicité

    def test_atomicite_saisies(self):
        with self.assertRaises(ValidationError):
            self.saisir(
                self.case(heures="8"),
                self.case(
                    tache=self.autre_tache,
                    heures="19"
                )
            )

        self.assertEqual(SaisieTemps.objects.count(), 0)
        self.assertEqual(FeuilleTemps.objects.count(), 0)

    # TEST 8 : Affectation et tâche terminée

    def test_tache_non_autorisee(self):
        self.tache.statut_tache = Tache.Statut.TERMINEE
        self.tache.save()

        with self.assertRaises(ValidationError):
            self.saisir(self.case())

        self.tache.statut_tache = Tache.Statut.ACTIVE
        self.tache.save()

        Affectation.objects.filter(
            tache=self.tache,
            utilisateur=self.dev
        ).update(est_active=False)

        with self.assertRaises(PermissionDenied):
            self.saisir(self.case())

    # TEST 9 : Soumission et verrouillage

    def test_soumission(self):
        self.saisir(self.case())

        feuilles = self.soumettre()

        self.assertEqual(len(feuilles), 1)

        feuille = FeuilleTemps.objects.get()

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.SOUMISE
        )
        self.assertIsNotNone(feuille.date_soumission)

        with self.assertRaises(ValidationError):
            self.saisir(self.case(heures="5"))

    # TEST 10 : Soumission de plusieurs feuilles

    def test_soumission_plusieurs_projets(self):
        self.saisir(
            self.case(heures="3"),
            self.case(
                tache=self.autre_tache,
                heures="2"
            )
        )

        feuilles = self.soumettre()

        self.assertEqual(len(feuilles), 2)

        self.assertEqual(
            FeuilleTemps.objects.filter(
                statut=FeuilleTemps.Statut.SOUMISE
            ).count(),
            2
        )

    # TEST 11 : Approbation définitive

    def test_approbation(self):
        self.saisir(self.case())
        feuille = self.soumettre()[0]

        feuille = approuver(
            acteur=self.gestionnaire,
            feuille=feuille
        )

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.APPROUVEE
        )

        self.assertEqual(
            feuille.approbateur,
            self.gestionnaire
        )

        with self.assertRaises(ValidationError):
            self.saisir(self.case(heures="5"))

        with self.assertRaises(ValidationError):
            SaisieTemps.objects.get().delete()

    # TEST 12 : Refus puis nouvelle soumission

    def test_refus_et_resoumission(self):
        self.saisir(self.case())
        feuille = self.soumettre()[0]

        with self.assertRaises(ValidationError):
            refuser(
                acteur=self.gestionnaire,
                feuille=feuille,
                motif=""
            )

        feuille = refuser(
            acteur=self.gestionnaire,
            feuille=feuille,
            motif="Corriger les heures"
        )

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.REFUSEE
        )
        self.assertEqual(
            feuille.commentaire_refus,
            "Corriger les heures"
        )

        # Correction du développeur
        self.saisir(self.case(heures="2"))

        # Nouvelle soumission
        feuille = self.soumettre()[0]

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.SOUMISE
        )

        self.assertEqual(feuille.commentaire_refus, "")
        self.assertIsNone(feuille.date_decision)

    # TEST 13 : Permissions d'approbation

    def test_permissions_approbation(self):
        self.saisir(self.case())
        feuille = self.soumettre()[0]

        # Gestionnaire d'un autre projet : interdit
        with self.assertRaises(PermissionDenied):
            approuver(
                acteur=self.autre_gestionnaire,
                feuille=feuille
            )

        # Développeur : interdit
        with self.assertRaises(PermissionDenied):
            approuver(
                acteur=self.dev,
                feuille=feuille
            )

        # Administrateur : autorisé
        feuille = approuver(
            acteur=self.admin,
            feuille=feuille
        )

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.APPROUVEE
        )
