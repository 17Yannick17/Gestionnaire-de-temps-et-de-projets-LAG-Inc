"""
Tests du tableau de bord du gestionnaire (maquette v3, écran 40) : calculs de projets/bilan.py et affichage.
"""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .bilan import bilan_projet
from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-tdb"
AUJOURDHUI = date(2026, 11, 2)


class TableauDeBordTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        role = lambda code: Role.objects.get(code_role=code)  # noqa: E731
        cls.mickael = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST, first_name="Mickael", last_name="Brassard",
            role=role(Role.Code.GESTIONNAIRE))
        cls.luis = Utilisateur.objects.create_user(
            "luis.andre@lag.example", MOT_DE_PASSE_TEST, first_name="Luis", last_name="André",
            role=role(Role.Code.GESTIONNAIRE))
        cls.julien = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=role(Role.Code.DEVELOPPEUR))
        cls.projet = Projet.objects.create(
            code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.mickael,
            heures_estimees_totales=100, date_debut=date(2026, 9, 7), date_echeance=date(2026, 12, 18))
        cls.autre = Projet.objects.create(
            code_projet="PRJ-2026-021", titre="Refonte intranet", gestionnaire=cls.mickael,
            heures_estimees_totales=50, date_echeance=date(2027, 1, 29))
        Projet.objects.create(code_projet="PRJ-2026-017", titre="Migration ERP", gestionnaire=cls.luis)

        tache = lambda nom, parent=None, estime=0, statut="ACTIVE": Tache.objects.create(  # noqa: E731
            projet=cls.projet, nom_tache=nom, tache_parente=parent, heures_estimees=estime, statut_tache=statut)
        cls.analyse = tache("Analyse")
        cls.ateliers = tache("Ateliers client", cls.analyse, 16)
        cls.specifications = tache("Spécifications", cls.analyse, 2)
        cls.tests = tache("Tests et déploiement")
        cls.recette = tache("Recette", cls.tests, 20, "EN_ATTENTE")

        # Saisies sur une feuille en brouillon (règles de SaisieTemps), puis statuts posés en base.
        feuille = FeuilleTemps.objects.create(employe=cls.julien, projet=cls.projet, annee=2026, semaine_numero=45)
        for t, heures in ((cls.ateliers, "18"), (cls.specifications, "4")):
            Affectation.objects.create(utilisateur=cls.julien, tache=t, est_active=True)
            SaisieTemps.objects.create(feuille=feuille, tache=t, date_saisie=AUJOURDHUI, heures_travaillees=Decimal(heures))
        Tache.objects.filter(pk=cls.ateliers.pk).update(statut_tache="TERMINEE")

    def test_budget_et_calendrier(self):
        b = bilan_projet(self.projet, AUJOURDHUI)["budget"]
        self.assertEqual(b["consomme"], 22)
        self.assertEqual(b["calendrier"], {"pourcent": 55, "ecoules": 56, "duree": 102})
        self.assertEqual(b["pastille"], "Dans le budget")
        self.assertIn("consomme moins vite que le temps passe", b["phrase"])
        self.assertEqual(b["restantes"], "78 h")
        self.assertEqual(b["jours_restants"], "46 jours")

    def test_depassements_lots_et_avancement(self):
        bilan = bilan_projet(self.projet, AUJOURDHUI)
        # Deux tâches de dernier niveau au-delà de leur estimé ; à écart égal, du code le plus haut au plus bas.
        self.assertEqual([(ligne["code"], ligne["ecart"]) for ligne in bilan["depassements"]],
                         [("1.2", Decimal("2")), ("1.1", Decimal("2"))])
        self.assertEqual(bilan["depassements"][0]["personne"], self.julien)
        self.assertEqual(bilan["ecart_total"], Decimal("4"))
        self.assertEqual(bilan["notes_depassement"],
                         ["1 Analyse (+4 h) n'est pas comptée à part : son écart vient de 1.1 et 1.2."])
        # Lots : estimé de leurs tâches de dernier niveau, réel de toute la branche, même échelle.
        self.assertEqual([(lot["code"], lot["estime"], lot["reel"], lot["consomme"]) for lot in bilan["lots"]],
                         [("1", Decimal("18"), Decimal("22"), 122), ("2", Decimal("20"), Decimal("0"), 0)])
        self.assertEqual(bilan["echelle"], Decimal("22"))
        self.assertEqual(bilan["lots"][0]["largeur_reel"], "100.00")  # point décimal, utilisable en CSS
        self.assertEqual([(s["code"], s["nombre"]) for s in bilan["avancement"]],
                         [("TERMINEE", 1), ("EN_REVISION", 0), ("ACTIVE", 1), ("EN_ATTENTE", 1)])
        self.assertEqual(bilan["pourcent_terminees"], 33)

    def test_hors_budget(self):
        Projet.objects.filter(pk=self.projet.pk).update(heures_estimees_totales=20)
        self.projet.refresh_from_db()
        b = bilan_projet(self.projet, AUJOURDHUI)["budget"]
        self.assertEqual(b["pastille"], "Hors budget")
        self.assertEqual(b["restantes"], "Dépassé de 2 h")
        self.assertTrue(b["phrase"].startswith("Le projet a dépassé son budget de 2 h"))

    def test_ecran(self):
        self.client.force_login(self.mickael)
        reponse = self.client.get(reverse("tableau_de_bord"))
        self.assertEqual(reponse.context["projet"], self.projet)  # échéance la plus proche
        self.assertContains(reponse, "Budget et calendrier")
        self.assertContains(reponse, "Tâches en dépassement")
        self.assertContains(reponse, "2 tâches · +4 h")
        self.assertContains(reponse, "Estimé et réel par lot")
        self.assertContains(reponse, "3 tâches de dernier niveau · 33 % terminées")
        self.assertContains(reponse, f'href="{reverse("projet_kanban", args=[self.projet.pk])}">Ouvrir le Kanban</a>')
        # Choix du projet : ses projets seulement.
        self.assertContains(reponse, f'href="?projet={self.autre.pk}"')
        self.assertNotContains(reponse, "PRJ-2026-017")

    def test_choix_du_projet(self):
        self.client.force_login(self.mickael)
        reponse = self.client.get(reverse("tableau_de_bord"), {"projet": self.autre.pk})
        self.assertEqual(reponse.context["projet"], self.autre)
        self.assertContains(reponse, "Aucune tâche au-delà de son estimé.")
        self.assertContains(reponse, "Dates du projet non définies")
        # Projet d'un autre gestionnaire : ignoré, retour au premier projet.
        luis_projet = Projet.objects.get(code_projet="PRJ-2026-017")
        reponse = self.client.get(reverse("tableau_de_bord"), {"projet": luis_projet.pk})
        self.assertEqual(reponse.context["projet"], self.projet)

    def test_sans_projet(self):
        self.client.force_login(self.luis)
        Projet.objects.filter(gestionnaire=self.luis).delete()
        reponse = self.client.get(reverse("tableau_de_bord"))
        self.assertContains(reponse, "Aucun projet pour l'instant")
        self.assertContains(reponse, reverse("projet_creer"))
