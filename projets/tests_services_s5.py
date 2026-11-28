
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps
from temps.services import enregistrer_saisies

from .models import Projet, Tache, Affectation
from .services import (
    modifier_projet,
    supprimer_projet,
    modifier_tache,
    projet_a_des_donnees,
)


class ServicesProjetsS5Tests(TestCase):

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

        cls.gestionnaire = creer(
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
            code_projet="S5-P01",
            titre="Projet initial",
            gestionnaire=cls.gestionnaire,
        )

        cls.parent = Tache.objects.create(
            projet=cls.projet,
            nom_tache="Lot",
        )

        cls.tache = Tache.objects.create(
            projet=cls.projet,
            tache_parente=cls.parent,
            nom_tache="Tâche",
            statut_tache=Tache.Statut.ACTIVE,
        )

        cls.affectation = Affectation.objects.create(
            tache=cls.tache,
            utilisateur=cls.dev,
        )

    def _modifier_projet(self, **options):

        champs = dict(
            acteur=self.gestionnaire,
            projet=self.projet,
            titre=" Projet modifié ",
            description="Description",
            date_debut=date(2026, 11, 26),
            date_echeance=date(2026, 12, 30),
            heures_estimees_totales=Decimal("40.50"),
            statut=Projet.Statut.TERMINE,
        )

        champs.update(options)

        return modifier_projet(**champs)

    def _modifier_tache(self, **options):

        champs = dict(
            acteur=self.gestionnaire,
            tache=self.tache,
            nom_tache=" Nouveau nom ",
            description="Description",
            heures_estimees=Decimal("2.50"),
            date_echeance=date(2026, 12, 15),
        )

        champs.update(options)

        return modifier_tache(**champs)

    def _feuille(self):

        return FeuilleTemps.objects.create(
            employe=self.dev,
            projet=self.projet,
            annee=2026,
            semaine_numero=48,
        )

    # ---- Modification des projets ----

    def test_modifier_projet(self):

        resultat = self._modifier_projet()

        self.projet.refresh_from_db()

        self.assertEqual(resultat, self.projet)
        self.assertEqual(self.projet.titre, "Projet modifié")
        self.assertEqual(self.projet.description, "Description")

        self.assertEqual(
            self.projet.date_debut,
            date(2026, 11, 26),
        )

        self.assertEqual(
            self.projet.date_echeance,
            date(2026, 12, 30),
        )

        self.assertEqual(
            self.projet.heures_estimees_totales,
            Decimal("40.50"),
        )

        self.assertEqual(
            self.projet.statut,
            Projet.Statut.TERMINE,
        )

        self.assertEqual(
            self.projet.code_projet,
            "S5-P01",
        )

        self.assertEqual(
            self.projet.gestionnaire,
            self.gestionnaire,
        )

    def test_statuts_valides(self):

        for statut in Projet.Statut.values:

            with self.subTest(statut=statut):

                self._modifier_projet(statut=statut)

                self.projet.refresh_from_db()

                self.assertEqual(
                    self.projet.statut,
                    statut,
                )

    def test_projet_invalide(self):

        cas = [
            dict(statut="INVALIDE"),
            dict(titre="  "),
            dict(heures_estimees_totales=-1),
            dict(date_echeance=date(2026, 11, 1)),
        ]

        for options in cas:

            with self.subTest(options=options):

                with self.assertRaises(ValidationError):
                    self._modifier_projet(**options)

        self.projet.refresh_from_db()

        self.assertEqual(
            self.projet.titre,
            "Projet initial",
        )

    def test_admin_modifie_projet(self):

        self._modifier_projet(acteur=self.admin)

        self.projet.refresh_from_db()

        self.assertEqual(
            self.projet.titre,
            "Projet modifié",
        )

    # ---- Transfert de projet ----

    def test_admin_transfere_projet(self):

        self._modifier_projet(
            acteur=self.admin,
            gestionnaire=self.autre,
        )

        self.projet.refresh_from_db()

        self.assertEqual(
            self.projet.gestionnaire,
            self.autre,
        )

        # L'ancien gestionnaire perd ses droits.
        with self.assertRaises(PermissionDenied):
            self._modifier_projet()

        # Le nouveau gestionnaire peut modifier le projet.
        self._modifier_projet(acteur=self.autre)

    def test_gestionnaire_ne_peut_pas_transferer(self):

        with self.assertRaises(PermissionDenied):

            self._modifier_projet(
                gestionnaire=self.autre
            )

    def test_transfert_vers_compte_invalide(self):

        for cible in (
            self.dev,
            self.admin,
            self.inactif,
        ):

            with self.subTest(cible=cible):

                with self.assertRaises(ValidationError):

                    self._modifier_projet(
                        acteur=self.admin,
                        gestionnaire=cible,
                    )

        self.projet.refresh_from_db()

        self.assertEqual(
            self.projet.gestionnaire,
            self.gestionnaire,
        )

    # ---- Permissions ----

    def test_permissions_des_trois_services(self):

        acteurs = (
            self.autre,
            self.dev,
            self.inactif,
            AnonymousUser(),
        )

        for acteur in acteurs:

            with self.subTest(acteur=acteur):

                with self.assertRaises(PermissionDenied):
                    self._modifier_projet(acteur=acteur)

                with self.assertRaises(PermissionDenied):
                    self._modifier_tache(acteur=acteur)

                with self.assertRaises(PermissionDenied):

                    supprimer_projet(
                        acteur=acteur,
                        projet=self.projet,
                    )

    def test_droits_relus_depuis_base(self):

        Utilisateur.objects.filter(
            pk=self.gestionnaire.pk
        ).update(is_active=False)

        with self.assertRaises(PermissionDenied):
            self._modifier_projet()

    def test_modele_refuse(self):

        Projet.objects.filter(
            pk=self.projet.pk
        ).update(est_template=True)

        with self.assertRaises(ValidationError):
            self._modifier_projet(acteur=self.admin)

        with self.assertRaises(ValidationError):

            supprimer_projet(
                acteur=self.admin,
                projet=self.projet,
            )

        with self.assertRaises(ValidationError):
            self._modifier_tache(acteur=self.admin)

    # ---- Modification des tâches ----

    def test_modifier_tache(self):

        self._modifier_tache()

        self.tache.refresh_from_db()

        self.assertEqual(
            self.tache.nom_tache,
            "Nouveau nom",
        )

        self.assertEqual(
            self.tache.description,
            "Description",
        )

        self.assertEqual(
            self.tache.heures_estimees,
            Decimal("2.50"),
        )

        self.assertEqual(
            self.tache.date_echeance,
            date(2026, 12, 15),
        )

        # Vérifier les informations conservées.
        self.assertEqual(
            self.tache.tache_parente,
            self.parent,
        )

        self.assertEqual(
            self.tache.projet,
            self.projet,
        )

        self.assertEqual(
            self.tache.statut_tache,
            Tache.Statut.ACTIVE,
        )

        self.assertTrue(
            self.tache.affectations.filter(
                pk=self.affectation.pk
            ).exists()
        )

    def test_admin_modifie_tache_et_estimation_zero(self):

        self._modifier_tache(
            acteur=self.admin,
            heures_estimees=0,
        )

        self.tache.refresh_from_db()

        self.assertEqual(
            self.tache.heures_estimees,
            0,
        )

    def test_tache_invalide(self):

        cas = [
            dict(heures_estimees=-1),
            dict(nom_tache="  "),
        ]

        for options in cas:

            with self.subTest(options=options):

                with self.assertRaises(ValidationError):
                    self._modifier_tache(**options)

        self.tache.refresh_from_db()

        self.assertEqual(
            self.tache.nom_tache,
            "Tâche",
        )

    # ---- Suppression des projets ----

    def test_supprimer_projet_et_hierarchie(self):

        enfant = Tache.objects.create(
            projet=self.projet,
            tache_parente=self.tache,
            nom_tache="Sous-tâche",
        )

        Affectation.objects.create(
            tache=enfant,
            utilisateur=self.dev,
            est_active=False,
        )

        self.assertFalse(
            projet_a_des_donnees(self.projet)
        )

        supprimer_projet(
            acteur=self.gestionnaire,
            projet=self.projet,
        )

        self.assertFalse(
            Projet.objects.filter(
                pk=self.projet.pk
            ).exists()
        )

        self.assertFalse(
            Tache.objects.filter(
                projet_id=self.projet.pk
            ).exists()
        )

        self.assertFalse(
            Affectation.objects.filter(
                pk=self.affectation.pk
            ).exists()
        )

        self.assertFalse(
            Affectation.objects.filter(
                tache_id=enfant.pk
            ).exists()
        )

        # Le développeur ne doit pas être supprimé.
        self.assertTrue(
            Utilisateur.objects.filter(
                pk=self.dev.pk
            ).exists()
        )

    def test_admin_supprime_projet_vide(self):

        projet = Projet.objects.create(
            code_projet="VIDE",
            titre="Vide",
            gestionnaire=self.autre,
        )

        pk = projet.pk

        supprimer_projet(
            acteur=self.admin,
            projet=projet,
        )

        self.assertFalse(
            Projet.objects.filter(pk=pk).exists()
        )

    def test_suppression_refusee_si_feuille_vide(self):

        self._feuille()

        self.assertTrue(
            projet_a_des_donnees(self.projet)
        )

        with self.assertRaises(ValidationError):

            supprimer_projet(
                acteur=self.admin,
                projet=self.projet,
            )

        self.assertTrue(
            Projet.objects.filter(
                pk=self.projet.pk
            ).exists()
        )

        self.assertTrue(
            Affectation.objects.filter(
                pk=self.affectation.pk
            ).exists()
        )

    def test_projet_termine_accepte_heures_et_suppression_refusee(self):

        self._modifier_projet(
            statut=Projet.Statut.TERMINE
        )

        enregistrer_saisies(
            employe=self.dev,
            annee=2026,
            semaine=48,
            saisies=[
                {
                    "tache": self.tache,
                    "date": date(2026, 11, 26),
                    "heures": "2.00",
                }
            ],
        )

        saisie = SaisieTemps.objects.get(
            tache=self.tache
        )

        with self.assertRaises(ValidationError):

            supprimer_projet(
                acteur=self.gestionnaire,
                projet=self.projet,
            )

        self.assertTrue(
            SaisieTemps.objects.filter(
                pk=saisie.pk
            ).exists()
        )

    def test_cycle_annule_toute_suppression(self):

        Tache.objects.filter(
            pk=self.parent.pk
        ).update(
            tache_parente=self.tache
        )

        with self.assertRaises(ValidationError):

            supprimer_projet(
                acteur=self.admin,
                projet=self.projet,
            )

        self.assertTrue(
            Tache.objects.filter(
                pk=self.parent.pk
            ).exists()
        )

        self.assertTrue(
            Affectation.objects.filter(
                pk=self.affectation.pk
            ).exists()
        )

    def test_transfert_conserve_historique_approbation(self):

        feuille = self._feuille()

        feuille.statut = FeuilleTemps.Statut.APPROUVEE
        feuille.approbateur = self.gestionnaire
        feuille.date_decision = timezone.now()

        feuille.save()

        self._modifier_projet(
            acteur=self.admin,
            gestionnaire=self.autre,
        )

        feuille.refresh_from_db()

        self.assertEqual(
            feuille.approbateur,
            self.gestionnaire,
        )

        self.assertEqual(
            feuille.statut,
            FeuilleTemps.Statut.APPROUVEE,
        )
