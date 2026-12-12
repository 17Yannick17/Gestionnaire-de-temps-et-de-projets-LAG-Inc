"""
Tests des écrans de la carte J3 (Sprint 4) : feuille de temps, approbations et détail d'une feuille.
Contrat : docs/sprint4/contrat_ecrans.md. Les gabarits fonctionnent avec les données de A1 (aujourd'hui)
et avec celles de A3 (plus tard), simulées ici avec les noms du contrat.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Role, Utilisateur
from projets.models import Affectation, Projet, Tache

from .models import FeuilleTemps, SaisieTemps
from .templatetags.heures import heures, periode_semaine

MOT_DE_PASSE_TEST = "motdepasse-test-J3"
ANNEE, SEMAINE = 2026, 47
LUNDI = date.fromisocalendar(ANNEE, SEMAINE, 1)
JOURS = [LUNDI + timedelta(days=i) for i in range(7)]


class FiltresHeuresTests(SimpleTestCase):
    def test_heures(self):
        self.assertEqual(heures(Decimal("2.50")), "2,5")
        self.assertEqual(heures(Decimal("8.00")), "8")
        self.assertEqual(heures(Decimal("9.25")), "9,25")
        self.assertEqual(heures(None), "")
        self.assertEqual(heures("abc"), "abc")  # valeur refusée, réaffichée telle quelle

    def test_periode_semaine(self):
        self.assertEqual(periode_semaine(SimpleNamespace(annee=2026, semaine_numero=47)), "du 16 au 22 novembre 2026")
        self.assertEqual(periode_semaine(SimpleNamespace(annee=2025, semaine_numero=53)), "")


class EcransTempsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        role = lambda code: Role.objects.get(code_role=code)  # noqa: E731
        cls.gestionnaire = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST, first_name="Mickael", last_name="Brassard",
            role=role(Role.Code.GESTIONNAIRE),
        )
        cls.developpeur = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=role(Role.Code.DEVELOPPEUR),
        )
        cls.projet = Projet.objects.create(code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.gestionnaire)
        cls.intranet = Projet.objects.create(code_projet="PRJ-2026-021", titre="Refonte intranet", gestionnaire=cls.gestionnaire)
        cls.roles = Tache.objects.create(projet=cls.projet, nom_tache="Gestion des rôles", heures_estimees=28, statut_tache="ACTIVE")
        cls.maquettes = Tache.objects.create(projet=cls.intranet, nom_tache="Maquettes intranet", heures_estimees=20, statut_tache="ACTIVE")
        cls.feuille = FeuilleTemps.objects.create(employe=cls.developpeur, projet=cls.projet, annee=ANNEE, semaine_numero=SEMAINE)
        cls.feuille_intranet = FeuilleTemps.objects.create(employe=cls.developpeur, projet=cls.intranet, annee=ANNEE, semaine_numero=SEMAINE)
        # Statuts posés directement en base : les règles de passage d'un statut à l'autre sont testées par Y2.
        FeuilleTemps.objects.filter(pk=cls.feuille.pk).update(
            statut="SOUMISE", date_soumission=timezone.make_aware(datetime(2026, 11, 20, 16, 5)))
        cls.feuille.refresh_from_db()

    def _requete(self, utilisateur, chemin="/"):
        requete = RequestFactory().get(chemin)
        requete.user = utilisateur
        return requete

    # ---- Avec les vues branchées par A3 ----

    def test_feuille_reliee_aux_saisies(self):
        self.client.force_login(self.developpeur)
        reponse = self.client.get(reverse("feuille_semaine", args=[ANNEE, SEMAINE]))
        self.assertTemplateUsed(reponse, "temps/feuille.html")
        self.assertContains(reponse, "Aucune tâche dans cette feuille")
        self.assertContains(reponse, "Du lundi 16 au dimanche 22 nov. 2026")
        self.assertContains(reponse, reverse("feuille_semaine", args=[ANNEE, 46]))
        self.assertContains(reponse, reverse("feuille_semaine", args=[ANNEE, 48]))
        self.assertContains(reponse, "dialogue-soumettre")  # la feuille Intranet est encore en brouillon

    def test_mes_taches_mene_a_la_feuille(self):
        Affectation.objects.create(
            utilisateur=self.developpeur,
            tache=self.roles,
            est_active=True
        )
        self.client.force_login(self.developpeur)

        with patch("projets.views.timezone.localdate", return_value=LUNDI):
            reponse = self.client.get(reverse("taches_liste"))

        self.assertContains(
            reponse,
            f'href="{reverse("feuille_temps")}">Continuer ma feuille</a>',
            html=False
        )
        self.assertContains(
            reponse,
            f'href="{reverse("feuille_temps")}#ligne-t{self.roles.pk}"'
        )
        self.assertNotContains(reponse, "disabled")

    def test_approbations_reliees_aux_feuilles(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("approbations"))
        self.assertTemplateUsed(reponse, "temps/approbations.html")
        # Semaine de la plus ancienne feuille à réviser, ouverte sur cette feuille (PNG 35).
        self.assertContains(reponse, "Temps · Semaine 47")
        self.assertContains(reponse, "File de révision")
        self.assertContains(reponse, "0 sur 1 feuille traitée")
        self.assertContains(reponse, "À réviser · 1")
        self.assertContains(reponse, f'href="{reverse("feuille_detail", args=[self.feuille.pk])}" aria-current="true"')
        self.assertContains(reponse, f'href="{reverse("approbations")}?semaine=2026-46"')
        self.assertContains(reponse, f'href="{reverse("approbations")}?semaine=2026-48"')

    def test_detail_pour_le_gestionnaire(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("feuille_detail", args=[self.feuille.pk]))
        self.assertTemplateUsed(reponse, "temps/feuille_detail.html")
        self.assertContains(reponse, "Aucune heure saisie dans cette feuille.")
        self.assertContains(reponse, reverse("feuille_approuver", args=[self.feuille.pk]))
        self.assertContains(reponse, reverse("feuille_refuser", args=[self.feuille.pk]))
        self.assertContains(reponse, 'name="motif"')
        self.assertContains(reponse, "En attente de votre révision")

    def test_detail_pour_le_developpeur(self):
        self.client.force_login(self.developpeur)
        reponse = self.client.get(reverse("feuille_detail", args=[self.feuille.pk]))
        self.assertNotContains(reponse, reverse("feuille_approuver", args=[self.feuille.pk]))
        self.assertContains(reponse, "Retour à ma feuille")
        self.assertContains(reponse, "attend la décision de Mickael Brassard")

    # ---- Avec les données de A3 (simulées, noms du contrat) ----

    def _ligne(self, tache, modifiable, heures_par_jour, notes=None):
        notes = notes or {}
        cases = [SimpleNamespace(date=j, heures=heures_par_jour.get(i), note=notes.get(i, ""),
                                 champ_heures=f"h-{tache.pk}-{j.isoformat()}", champ_note=f"n-{tache.pk}-{j.isoformat()}")
                 for i, j in enumerate(JOURS)]
        total = sum((h for h in heures_par_jour.values()), Decimal(0))
        return SimpleNamespace(tache=tache, modifiable=modifiable, total=total, cases=cases)

    def _contexte_feuille(self, **autres):
        contexte = {
            "annee": ANNEE, "semaine": SEMAINE, "jours": JOURS,
            "semaine_precedente": {"annee": ANNEE, "semaine": 46}, "semaine_suivante": {"annee": ANNEE, "semaine": 48},
            "lignes": [
                self._ligne(self.roles, False, {0: Decimal("7.5")}, {0: "Écran des rôles"}),
                self._ligne(self.maquettes, True, {0: Decimal("2.50"), 1: Decimal("9")}, {1: "Maquettes"}),
            ],
            "feuilles": [self.feuille, self.feuille_intranet],
            "totaux_jours": [Decimal("10"), Decimal("9")] + [Decimal(0)] * 5, "total_semaine": Decimal("19"),
            "peut_soumettre": True, "erreurs": [],
        }
        contexte.update(autres)
        return contexte

    def _rendre_feuille(self, **autres):
        return render_to_string("temps/feuille.html", self._contexte_feuille(**autres),
                                request=self._requete(self.developpeur, reverse("feuille_semaine", args=[ANNEE, SEMAINE])))

    def test_feuille_avec_A3(self):
        html = self._rendre_feuille()
        # Champs de la ligne modifiable, aux noms du contrat ; heures affichées sans zéros inutiles.
        self.assertIn(f'name="h-{self.maquettes.pk}-2026-11-16" value="2,5"', html)
        self.assertIn(f'name="n-{self.maquettes.pk}-2026-11-17" value="Maquettes"', html)
        # La ligne de la feuille soumise est en lecture seule : pas de champ.
        self.assertNotIn(f'name="h-{self.roles.pk}-', html)
        self.assertIn('data-heures="7,5"', html)
        self.assertIn("Feuille PRJ-2026-014 soumise le 20 nov. 2026 à 16 h 05.", html)
        # Saisie sans note (2,5 h lundi) et jour au-delà de 8 h signalés.
        self.assertIn("lag-grille__case--sans-note", html)
        self.assertIn("lag-grille__jour-total--depasse", html)
        self.assertIn(">Enregistrer</button>", html)
        self.assertIn(f'action="{reverse("feuille_soumettre", args=[ANNEE, SEMAINE])}"', html)
        self.assertIn("dialogue-soumettre", html)

    def test_feuille_refusee_puis_verrouillee(self):
        FeuilleTemps.objects.filter(pk=self.feuille_intranet.pk).update(
            statut="REFUSEE", approbateur=self.gestionnaire, commentaire_refus="Il manque les notes du lundi.",
            date_decision=timezone.make_aware(datetime(2026, 11, 23, 10, 2)))
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(
            statut="APPROUVEE", approbateur=self.gestionnaire, date_decision=timezone.make_aware(datetime(2026, 11, 23, 9, 14)))
        feuilles = list(FeuilleTemps.objects.filter(employe=self.developpeur).select_related("projet", "approbateur"))
        html = self._rendre_feuille(feuilles=feuilles)
        self.assertIn("Motif : « Il manque les notes du lundi. »", html)
        self.assertIn("approuvée par Mickael Brassard le 23 nov. 2026 à 9 h 14.", html)
        self.assertIn("Feuille verrouillée : aucune modification ni suppression possible.", html)

    def test_lignes_en_lecture_selon_la_feuille(self):
        # Maquettes 34 et 39 : soumise (cases colorées), approuvée (chiffres simples, zéros affichés), tâche fermée (hachures).
        html = self._rendre_feuille()
        self.assertIn("lag-grille__ligne--lecture lag-grille__ligne--soumise", html)
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(statut="APPROUVEE")
        feuilles = list(FeuilleTemps.objects.filter(employe=self.developpeur).select_related("projet"))
        html = self._rendre_feuille(feuilles=feuilles)
        self.assertIn("lag-grille__ligne--approuvee", html)
        self.assertIn('data-heures="" data-jour="1">0</span>', html)
        Tache.objects.filter(pk=self.roles.pk).update(statut_tache="TERMINEE")
        self.roles.refresh_from_db()
        html = self._rendre_feuille(feuilles=feuilles)
        self.assertIn("lag-grille__ligne--fermee", html)

    def test_feuille_entierement_verrouillee(self):
        lignes = [self._ligne(self.roles, False, {0: Decimal("7.5")})]
        html = self._rendre_feuille(lignes=lignes, peut_soumettre=False)
        self.assertNotIn(">Enregistrer</button>", html)
        self.assertNotIn("dialogue-soumettre", html)
        self.assertIn("Rien à soumettre", html)

    def test_feuille_sans_tache_et_erreur(self):
        html = self._rendre_feuille(lignes=[], feuilles=[], peut_soumettre=False)
        self.assertIn("Aucune tâche dans cette feuille", html)
        self.assertIn("Enregistrez d'abord des heures", html)
        html = self._rendre_feuille(erreurs=["Les heures doivent être supérieures à 0."])
        self.assertIn("Vos heures n'ont pas été enregistrées.", html)
        self.assertIn("Les heures doivent être supérieures à 0.", html)

    def test_approbations_semaine_sans_feuille(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("approbations"), {"semaine": "2026-46"})
        self.assertContains(reponse, "Aucune feuille pour la semaine 46.")
        self.assertContains(reponse, "Aucune feuille à réviser cette semaine.")
        self.assertContains(reponse, f'href="{reverse("approbations")}?semaine=2026-47"')
        self.assertNotContains(reponse, "dialogue-approuver")
        # Semaine illisible : retour à la semaine par défaut.
        reponse = self.client.get(reverse("approbations"), {"semaine": "abc"})
        self.assertContains(reponse, "Temps · Semaine 47")

    def test_detail_avec_saisies(self):
        Tache.objects.filter(pk=self.roles.pk).update(heures_estimees=10)
        # Les saisies se font sur une feuille en brouillon, par un développeur affecté ; puis la feuille est soumise.
        Affectation.objects.create(utilisateur=self.developpeur, tache=self.roles, est_active=True)
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(statut="BROUILLON")
        self.feuille.refresh_from_db()
        for jour, heures_jour, note in ((0, "7.50", "Écran des rôles"), (1, "6", ""), (1, "3", "Tests")):
            SaisieTemps.objects.create(feuille=self.feuille, tache=self.roles, date_saisie=JOURS[jour],
                                       heures_travaillees=Decimal(heures_jour), commentaire=note)
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(statut="SOUMISE")
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("feuille_detail", args=[self.feuille.pk]))
        html = reponse.content.decode()
        self.assertIn("semaine 47, du 16 au 22 nov. 2026", html)
        self.assertIn("<dt>Total</dt><dd>16,5 h</dd>", html)
        self.assertIn("<dt>Jours</dt><dd>2</dd>", html)
        # Points à vérifier : mardi au-delà de 8 h, tâche au-delà de l'estimé, une saisie sans note.
        self.assertIn("3 points", html)
        self.assertIn("Mardi 17 nov. : 9 h.", html)
        self.assertIn("dépasse son estimé de 6,5 h.", html)
        self.assertIn("Saisie sans note :", html)
        self.assertIn("lag-jour--trop", html)
        self.assertIn("aria-label=\"Au-delà de l'estimé\"", html)
        self.assertIn("165 %", html)
        self.assertIn("Voir les 2 notes de saisie", html)
        self.assertIn("16,5&nbsp;h", html)
        self.assertIn("dialogue-approuver", html)
        self.assertIn("approbation.js", html)

    def test_detail_approuve(self):
        FeuilleTemps.objects.filter(pk=self.feuille.pk).update(
            statut="APPROUVEE", approbateur=self.gestionnaire, date_decision=timezone.make_aware(datetime(2026, 11, 23, 9, 14)))
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("feuille_detail", args=[self.feuille.pk]))
        self.assertContains(reponse, "1 sur 1 feuille traitée")
        self.assertContains(reponse, "Traitées · 1")
        self.assertContains(reponse, "Approuvée par Mickael Brassard le 23 nov. 2026 à 9 h 14.")
        self.assertNotContains(reponse, "dialogue-approuver")

    def test_retour_a_mes_taches(self):
        # Correctif : une sortie explicite vers « Mes tâches », dans le bandeau et sous la grille.
        html = self._rendre_feuille()
        self.assertEqual(html.count(f'href="{reverse("taches_liste")}">Retour à mes tâches</a>'), 2)

    def test_etapes_suivent_le_statut_de_la_semaine(self):
        # Brouillon en cours (feuille de l'intranet) : l'étape 1 est l'étape courante.
        html = self._rendre_feuille()
        self.assertIn("Saisie en cours", html)
        self.assertRegex(html, r'lag-etape-feuille--courante" aria-current="step">\s*<span class="lag-etape-feuille__pastille" aria-hidden="true">1</span>')
        # Les deux feuilles soumises : l'étape 2 devient courante et l'étape 1 n'annonce plus une saisie en cours.
        FeuilleTemps.objects.filter(pk=self.feuille_intranet.pk).update(statut="SOUMISE")
        feuilles = list(FeuilleTemps.objects.filter(employe=self.developpeur).select_related("projet"))
        html = self._rendre_feuille(feuilles=feuilles)
        self.assertIn("Saisie terminée", html)
        self.assertNotIn("Saisie en cours", html)
        self.assertIn("En attente de la décision", html)
        self.assertRegex(html, r'lag-etape-feuille--courante" aria-current="step">\s*<span class="lag-etape-feuille__pastille" aria-hidden="true">2</span>')
