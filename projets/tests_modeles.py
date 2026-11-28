
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .models import Affectation, Projet, Tache
from .modeles import (
    enregistrer_comme_modele,
    creer_projet_depuis_modele,
    supprimer_modele,
)


class ModelesS5Tests(TestCase):

    @classmethod
    def setUpTestData(cls):

        def creer(email, code, **options):

            return Utilisateur.objects.create_user(
                email=email,
                password="Test!2026-Securise",
                first_name="Jean",
                last_name="Test",
                role=Role.objects.get(code_role=code),
                **options,
            )

        cls.admin = creer(
            "admin@example.com",
            Role.Code.ADMIN,
        )

        cls.gest = creer(
            "gest@example.com",
            Role.Code.GESTIONNAIRE,
        )

        cls.autre = creer(
            "autre@example.com",
            Role.Code.GESTIONNAIRE,
        )

        cls.dev = creer(
            "dev@example.com",
            Role.Code.DEVELOPPEUR,
        )

        cls.inactif = creer(
            "inactif@example.com",
            Role.Code.GESTIONNAIRE,
            is_active=False,
        )

        cls.projet = Projet.objects.create(
            code_projet="PRJ-001",
            titre="Projet initial",
            description="Description initiale",
            gestionnaire=cls.gest,
            statut=Projet.Statut.TERMINE,
            heures_estimees_totales=40,
            date_debut=date(2026, 11, 23),
            date_echeance=date(2026, 12, 10),
        )

        cls.parent = Tache.objects.create(
            projet=cls.projet,
            nom_tache="Lot",
            heures_estimees=10,
            description="Analyse",
            statut_tache=Tache.Statut.TERMINEE,
            date_echeance=date(2026, 12, 1),
        )

        cls.enfant = Tache.objects.create(
            projet=cls.projet,
            tache_parente=cls.parent,
            nom_tache="Analyse",
            heures_estimees=5,
            statut_tache=Tache.Statut.ACTIVE,
        )

        cls.petit = Tache.objects.create(
            projet=cls.projet,
            tache_parente=cls.enfant,
            nom_tache="Détail",
            heures_estimees=2,
        )

        Affectation.objects.create(
            tache=cls.enfant,
            utilisateur=cls.dev,
        )

        feuille = FeuilleTemps.objects.create(
            employe=cls.dev,
            projet=cls.projet,
            annee=2026,
            semaine_numero=48,
        )

        SaisieTemps.objects.create(
            feuille=feuille,
            tache=cls.enfant,
            date_saisie=date(2026, 11, 26),
            heures_travaillees=Decimal("2.00"),
        )

    def _modele(self, **options):

        champs = dict(
            acteur=self.gest,
            projet=self.projet,
            code_projet="MOD-001",
            titre="Modèle standard",
        )

        champs.update(options)

        return enregistrer_comme_modele(**champs)

    def _projet(self, modele, **options):

        champs = dict(
            acteur=self.autre,
            modele=modele,
            code_projet="PRJ-002",
        )

        champs.update(options)

        return creer_projet_depuis_modele(**champs)

    def _verifier_structure(self, projet):

        self.assertEqual(
            projet.taches.count(), 3
        )

        lot = projet.taches.get(nom_tache="Lot")

        enfant = projet.taches.get(
            nom_tache="Analyse"
        )

        petit = projet.taches.get(
            nom_tache="Détail"
        )

        self.assertIsNone(lot.tache_parente_id)

        self.assertEqual(
            enfant.tache_parente_id,
            lot.pk,
        )

        self.assertEqual(
            petit.tache_parente_id,
            enfant.pk,
        )

        self.assertEqual(lot.description, "Analyse")
        self.assertEqual(lot.heures_estimees, 10)
        self.assertEqual(enfant.heures_estimees, 5)
        self.assertEqual(petit.heures_estimees, 2)

        self.assertFalse(
            projet.taches.exclude(
                statut_tache=Tache.Statut.EN_ATTENTE
            ).exists()
        )

        self.assertFalse(
            projet.taches.exclude(
                date_echeance=None
            ).exists()
        )

        self.assertFalse(
            Affectation.objects.filter(
                tache__projet=projet
            ).exists()
        )

        self.assertFalse(
            projet.feuilles_temps.exists()
        )

        self.assertFalse(
            SaisieTemps.objects.filter(
                tache__projet=projet
            ).exists()
        )

    # ---- Enregistrement des modèles ----

    def test_enregistrer_modele(self):

        modele = self._modele()

        self.assertTrue(modele.est_template)

        self.assertEqual(
            modele.code_projet, "MOD-001"
        )

        self.assertEqual(
            modele.titre, "Modèle standard"
        )

        self.assertEqual(
            modele.gestionnaire, self.gest
        )

        self.assertEqual(
            modele.description,
            self.projet.description,
        )

        self.assertEqual(
            modele.heures_estimees_totales, 40
        )

        self.assertEqual(
            modele.statut,
            Projet.Statut.EN_ATTENTE,
        )

        self.assertIsNone(modele.date_debut)
        self.assertIsNone(modele.date_echeance)

        self._verifier_structure(modele)

        # Vérifier que le projet original est intact.

        self.projet.refresh_from_db()
        self.parent.refresh_from_db()

        self.assertEqual(
            self.projet.statut,
            Projet.Statut.TERMINE,
        )

        self.assertEqual(
            self.parent.statut_tache,
            Tache.Statut.TERMINEE,
        )

        self.assertEqual(
            self.projet.taches.count(), 3
        )

        self.assertEqual(
            self.projet.feuilles_temps.count(), 1
        )

        self.assertEqual(
            Affectation.objects.filter(
                tache__projet=self.projet
            ).count(), 1
        )

        self.assertEqual(
            SaisieTemps.objects.filter(
                tache__projet=self.projet
            ).count(), 1
        )

    def test_admin_cree_modele(self):

        modele = self._modele(
            acteur=self.admin
        )

        self.assertEqual(
            modele.gestionnaire,
            self.admin,
        )

    def test_permissions_enregistrement(self):

        acteurs = (
            self.autre,
            self.dev,
            self.inactif,
            AnonymousUser(),
        )

        for acteur in acteurs:

            with self.subTest(acteur=acteur):

                with self.assertRaises(PermissionDenied):

                    self._modele(acteur=acteur)

    def test_code_modele_invalide(self):

        codes = (
            "PRJ-001",
            "prj-001",
            " ",
            "x" * 21,
        )

        for code in codes:

            with self.subTest(code=code):

                with self.assertRaises(ValidationError):

                    self._modele(code_projet=code)

        self.assertFalse(
            Projet.objects.filter(
                est_template=True
            ).exists()
        )

    def test_ne_pas_enregistrer_un_modele_comme_modele(self):

        modele = self._modele()

        with self.assertRaises(ValidationError):

            self._modele(
                projet=modele,
                code_projet="MOD-002",
            )

    # ---- Création depuis un modèle ----

    def test_creer_depuis_modele_partage(self):

        modele = self._modele()

        projet = self._projet(modele)

        self.assertFalse(projet.est_template)

        self.assertEqual(
            projet.gestionnaire,
            self.autre,
        )

        self.assertEqual(
            projet.code_projet, "PRJ-002"
        )

        self.assertEqual(
            projet.titre, modele.titre
        )

        self.assertEqual(
            projet.description,
            modele.description,
        )

        self.assertEqual(
            projet.heures_estimees_totales,
            modele.heures_estimees_totales,
        )

        self.assertEqual(
            projet.statut,
            Projet.Statut.ACTIF,
        )

        self._verifier_structure(projet)

        self.assertFalse(
            projet.taches.filter(
                pk__in=modele.taches.values("pk")
            ).exists()
        )

    def test_personnaliser_projet(self):

        modele = self._modele()

        projet = self._projet(
            modele,
            titre="Projet client",
            description="",
            heures_estimees_totales=0,
            date_debut=date(2026, 12, 1),
            date_echeance=date(2026, 12, 30),
        )

        self.assertEqual(
            projet.titre, "Projet client"
        )

        self.assertEqual(
            projet.description, ""
        )

        self.assertEqual(
            projet.heures_estimees_totales, 0
        )

        self.assertEqual(
            projet.date_debut,
            date(2026, 12, 1),
        )

        self.assertEqual(
            projet.date_echeance,
            date(2026, 12, 30),
        )

        self._verifier_structure(projet)

    def test_projets_independants(self):

        modele = self._modele()

        premier = self._projet(modele)

        second = self._projet(
            modele,
            code_projet="PRJ-003",
        )

        premier.taches.filter(
            nom_tache="Lot"
        ).update(
            nom_tache="Modifié"
        )

        self.assertTrue(
            second.taches.filter(
                nom_tache="Lot"
            ).exists()
        )

        self.assertTrue(
            modele.taches.filter(
                nom_tache="Lot"
            ).exists()
        )

    def test_admin_choisit_gestionnaire(self):

        modele = self._modele()

        projet = self._projet(
            modele,
            acteur=self.admin,
            gestionnaire=self.gest,
        )

        self.assertEqual(
            projet.gestionnaire,
            self.gest,
        )

    def test_gestionnaire_invalide(self):

        modele = self._modele()

        responsables = (
            None,
            self.dev,
            self.inactif,
            self.admin,
        )

        for responsable in responsables:

            with self.subTest(responsable=responsable):

                with self.assertRaises(ValidationError):

                    self._projet(
                        modele,
                        acteur=self.admin,
                        gestionnaire=responsable,
                    )

        with self.assertRaises(PermissionDenied):

            self._projet(
                modele,
                gestionnaire=self.gest,
            )

    def test_creation_refusee(self):

        modele = self._modele()

        for acteur in (
            self.dev,
            self.inactif,
            AnonymousUser(),
        ):

            with self.subTest(acteur=acteur):

                with self.assertRaises(PermissionDenied):

                    self._projet(
                        modele,
                        acteur=acteur,
                    )

        cas = [
            dict(code_projet="MOD-001"),
            dict(titre=" "),
            dict(heures_estimees_totales=-1),

            dict(
                date_debut=date(2026, 12, 10),
                date_echeance=date(2026, 12, 1),
            ),
        ]

        for options in cas:

            with self.subTest(options=options):

                with self.assertRaises(ValidationError):

                    self._projet(
                        modele,
                        **options,
                    )

        with self.assertRaises(ValidationError):

            self._projet(self.projet)

        self.assertEqual(
            Projet.objects.count(), 2
        )

    def test_cycle_annule_copie(self):

        Tache.objects.filter(
            pk=self.parent.pk
        ).update(
            tache_parente=self.petit
        )

        with self.assertRaises(ValidationError):

            self._modele()

        self.assertFalse(
            Projet.objects.filter(
                est_template=True
            ).exists()
        )

    # ---- Suppression des modèles ----

    def test_supprimer_modele_sans_effet_sur_projets(self):

        modele = self._modele()

        projet = self._projet(modele)

        pk = modele.pk

        supprimer_modele(
            acteur=self.gest,
            modele=modele,
            code_confirmation="MOD-001",
        )

        self.assertFalse(
            Projet.objects.filter(
                pk=pk
            ).exists()
        )

        self.assertFalse(
            Tache.objects.filter(
                projet_id=pk
            ).exists()
        )

        self._verifier_structure(projet)

        self.assertTrue(
            Projet.objects.filter(
                pk=self.projet.pk
            ).exists()
        )

    def test_admin_supprime_modele(self):

        modele = self._modele()

        supprimer_modele(
            acteur=self.admin,
            modele=modele,
            code_confirmation="MOD-001",
        )

        self.assertFalse(
            Projet.objects.filter(
                pk=modele.pk
            ).exists()
        )

    def test_suppression_refusee(self):

        modele = self._modele()

        acteurs = (
            self.autre,
            self.dev,
            self.inactif,
            AnonymousUser(),
        )

        for acteur in acteurs:

            with self.subTest(acteur=acteur):

                with self.assertRaises(PermissionDenied):

                    supprimer_modele(
                        acteur=acteur,
                        modele=modele,
                        code_confirmation="MOD-001",
                    )

        for code in (
            "FAUX",
            "mod-001",
            " MOD-001 ",
        ):

            with self.subTest(code=code):

                with self.assertRaises(ValidationError):

                    supprimer_modele(
                        acteur=self.gest,
                        modele=modele,
                        code_confirmation=code,
                    )

        with self.assertRaises(ValidationError):

            supprimer_modele(
                acteur=self.admin,
                modele=self.projet,
                code_confirmation="PRJ-001",
            )

        self.assertEqual(
            modele.taches.count(), 3
        )

    def test_suppression_protegee_si_donnees_anormales(self):

        modele = self._modele()

        Affectation.objects.create(
            tache=modele.taches.get(nom_tache="Lot"),
            utilisateur=self.dev,
        )

        with self.assertRaises(ValidationError):

            supprimer_modele(
                acteur=self.gest,
                modele=modele,
                code_confirmation="MOD-001",
            )

        self.assertEqual(
            modele.taches.count(), 3
        )

    def test_modele_vide(self):

        self.projet = Projet.objects.create(
            code_projet="VIDE",
            titre="Vide",
            gestionnaire=self.gest,
        )

        modele = self._modele()

        projet = self._projet(modele)

        self.assertFalse(
            projet.taches.exists()
        )

        supprimer_modele(
            acteur=self.gest,
            modele=modele,
            code_confirmation="MOD-001",
        )
