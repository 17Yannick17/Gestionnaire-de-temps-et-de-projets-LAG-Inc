"""Tests de l'écran « Mes tâches » aligné sur la maquette v3, écran 29 (carte J3 du Sprint 3)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-J3"


class MesTachesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        gestionnaire = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST,
            first_name="Mickael", last_name="Brassard",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE),
        )
        cls.julien = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST,
            first_name="Julien", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR),
        )
        cls.projet = Projet.objects.create(code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=gestionnaire)
        aujourdhui = timezone.localdate()
        cls.active = Tache.objects.create(projet=cls.projet, nom_tache="Gestion des rôles", statut_tache="ACTIVE",
                                          heures_estimees=10, date_echeance=aujourdhui + timedelta(days=3))
        cls.depassee = Tache.objects.create(projet=cls.projet, nom_tache="Maquettes intranet", statut_tache="ACTIVE",
                                            heures_estimees=4, date_echeance=aujourdhui + timedelta(days=5))
        cls.terminee = Tache.objects.create(projet=cls.projet, nom_tache="Revue des accès", statut_tache="ACTIVE",
                                            heures_estimees=6, date_echeance=aujourdhui - timedelta(days=2))
        for tache in (cls.active, cls.depassee, cls.terminee):
            Affectation.objects.create(tache=tache, utilisateur=cls.julien)

        # Heures saisies cette semaine, le lundi (toujours une date passée ou le jour même).
        annee, semaine, _ = aujourdhui.isocalendar()
        lundi = aujourdhui - timedelta(days=aujourdhui.weekday())
        feuille = FeuilleTemps.objects.create(employe=cls.julien, projet=cls.projet, annee=annee, semaine_numero=semaine)
        SaisieTemps.objects.create(feuille=feuille, tache=cls.active, date_saisie=lundi, heures_travaillees=Decimal("2.5"))
        SaisieTemps.objects.create(feuille=feuille, tache=cls.depassee, date_saisie=lundi, heures_travaillees=Decimal("5"))
        SaisieTemps.objects.create(feuille=feuille, tache=cls.terminee, date_saisie=lundi, heures_travaillees=Decimal("6"))
        # La tâche se termine après la saisie (on ne peut pas saisir sur une tâche terminée).
        Tache.objects.filter(pk=cls.terminee.pk).update(statut_tache="TERMINEE")
        cls.lundi = lundi

    def setUp(self):
        self.client.force_login(self.julien)
        self.reponse = self.client.get(reverse("taches_liste"))

    def test_heures_reelles_et_avancement(self):
        taches = {t.nom_tache: t for t in self.reponse.context["taches"]}
        self.assertEqual(taches["Gestion des rôles"].heures_reelles, Decimal("2.5"))
        self.assertEqual(taches["Gestion des rôles"].avancement, 25)
        self.assertFalse(taches["Gestion des rôles"].depasse)
        self.assertEqual(taches["Maquettes intranet"].avancement, 125)
        self.assertTrue(taches["Maquettes intranet"].depasse)

    def test_taches_terminees_dans_taches_fermees(self):
        actives = [t.nom_tache for t in self.reponse.context["taches_actives"]]
        fermees = [t.nom_tache for t in self.reponse.context["taches_fermees"]]
        self.assertEqual(actives, ["Gestion des rôles", "Maquettes intranet"])
        self.assertEqual(fermees, ["Revue des accès"])
        self.assertContains(self.reponse, "Tâches fermées")

    def test_carte_ma_semaine(self):
        semaine = self.reponse.context["semaine"]
        self.assertEqual(semaine["numero"], timezone.localdate().isocalendar()[1])
        self.assertEqual(semaine["total"], Decimal("13.5"))
        self.assertEqual(semaine["statut_libelle"], "Brouillon")
        self.assertNotIn(self.lundi, semaine["jours_vides"])
        self.assertContains(self.reponse, f"Ma semaine {semaine['numero']}")
        self.assertContains(self.reponse, "saisies sur 40 h")

    def test_boutons_de_saisie_menent_a_la_feuille(self):
        # Sprint 4 (carte J3) : « Continuer ma feuille » et « Saisir » ouvrent la feuille de la semaine.
        self.assertContains(self.reponse, f'href="{reverse("feuille_temps")}">Continuer ma feuille</a>')
        self.assertContains(self.reponse, f'class="lag-bouton-saisir" href="{reverse("feuille_temps")}#ligne-t', count=2)

    def test_libelle_du_bouton_suit_le_statut_de_la_semaine(self):
        # Correctif : une feuille soumise ou approuvée n'est plus modifiable, le bouton ne propose plus de continuer.
        for statut, libelle in (("SOUMISE", "Voir ma feuille"), ("APPROUVEE", "Voir ma feuille"),
                                ("REFUSEE", "Corriger ma feuille"), ("BROUILLON", "Continuer ma feuille")):
            with self.subTest(statut=statut):
                FeuilleTemps.objects.filter(employe=self.julien).update(statut=statut)
                reponse = self.client.get(reverse("taches_liste"))
                self.assertContains(reponse, f'href="{reverse("feuille_temps")}">{libelle}</a>')
