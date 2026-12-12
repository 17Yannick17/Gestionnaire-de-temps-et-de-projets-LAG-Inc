"""
Tests des écrans de la carte J1 (Sprint 4) : Nouvelle tâche, Fiche de tâche, Affectation.
Contrat : docs/sprint4/contrat_ecrans.md. Les gabarits doivent fonctionner avec les données de A1 (aujourd'hui)
et avec celles de A2 (plus tard) : les secondes sont simulées ici avec les noms du contrat.
"""

from datetime import date, timedelta
from decimal import Decimal

from django import forms
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-J1"


class EcransTachesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gestionnaire = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST, first_name="Mickael", last_name="Brassard",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE),
        )
        cls.julien = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR),
        )
        cls.projet = Projet.objects.create(code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.gestionnaire,
                                           heures_estimees_totales=240)
        cls.parent = Tache.objects.create(projet=cls.projet, nom_tache="Développement", heures_estimees=80)
        cls.tache = Tache.objects.create(projet=cls.projet, nom_tache="Gestion des rôles", tache_parente=cls.parent,
                                         heures_estimees=28, statut_tache="ACTIVE", date_echeance=date.today() + timedelta(days=3))
        Affectation.objects.create(tache=cls.tache, utilisateur=cls.julien)

    # ---- Avec les vues actuelles (données de A1) ----

    def test_nouvelle_tache(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("tache_creer", args=[self.projet.pk]))
        self.assertTemplateUsed(reponse, "projets/tache_creer.html")
        for champ in ("nom_tache", "description", "heures_estimees", "date_echeance", "statut_tache"):
            self.assertContains(reponse, f'name="{champ}"')
        self.assertContains(reponse, 'value="EN_ATTENTE" checked')
        self.assertContains(reponse, "Créer la tâche")

    def test_nouvelle_sous_tache(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("tache_creer", args=[self.projet.pk]) + f"?parent={self.parent.pk}")
        # PNG 27 : le lot parent est choisi dans la liste « Lot parent », déjà positionné sur la tâche de l'adresse.
        self.assertContains(reponse, "Nouvelle tâche")
        self.assertContains(reponse, f'<option value="{self.parent.pk}"')
        self.assertRegex(reponse.content.decode(), rf'<option value="{self.parent.pk}"[^>]* selected>')
        self.assertContains(reponse, "Créer la tâche")

    def test_fiche_pour_le_gestionnaire(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("tache_detail", args=[self.tache.pk]))
        self.assertTemplateUsed(reponse, "projets/tache_detail.html")
        self.assertContains(reponse, "Gestion des rôles")
        self.assertContains(reponse, reverse("tache_statut", args=[self.tache.pk]))
        self.assertContains(reponse, 'name="statut" value="ACTIVE" checked')
        self.assertContains(reponse, reverse("tache_affectations", args=[self.tache.pk]))

    def test_fiche_enregistrer_grise_tant_que_le_statut_ne_change_pas(self):
        self.client.force_login(self.gestionnaire)
        html = self.client.get(reverse("tache_detail", args=[self.tache.pk])).content.decode()
        # Le script grise les deux boutons « Enregistrer » ; sans lui, ils restent actifs.
        self.assertIn("js/fiche_tache.js", html)
        self.assertIn('<span id="aide-enregistrer-fiche" hidden>Choisissez un autre statut pour enregistrer.</span>', html)
        self.assertIn('<button class="lag-bouton-clair" type="submit" form="formulaire-fiche">Enregistrer</button>', html)
        self.assertNotIn("disabled>Enregistrer", html)
        # Après l'enregistrement, la fiche revient avec le nouveau statut coché et le message de confirmation.
        reponse = self.client.post(reverse("tache_statut", args=[self.tache.pk]),
                                   {"statut": "EN_REVISION", "next": reverse("tache_detail", args=[self.tache.pk])}, follow=True)
        self.assertContains(reponse, 'name="statut" value="EN_REVISION" checked')
        self.assertContains(reponse, "Statut de « Gestion des rôles » : En révision.")

    def test_fiche_en_lecture_seule_pour_le_developpeur_affecte(self):
        self.client.force_login(self.julien)
        reponse = self.client.get(reverse("tache_detail", args=[self.tache.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, reverse("tache_statut", args=[self.tache.pk]))
        self.assertContains(reponse, "Seul le gestionnaire du projet peut modifier cette fiche.")
        self.assertNotContains(reponse, "js/fiche_tache.js")

    def test_affectation(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("tache_affectations", args=[self.tache.pk]))
        self.assertTemplateUsed(reponse, "projets/tache_affectations.html")
        self.assertContains(reponse, "Retour à la fiche")

    def test_liens_depuis_mes_taches_et_le_tableau_de_bord(self):
        self.client.force_login(self.julien)
        self.assertContains(self.client.get(reverse("taches_liste")), reverse("tache_detail", args=[self.tache.pk]))
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("tableau_de_bord"))
        # Écran 40 : le tableau de bord mène au Kanban du projet affiché.
        self.assertContains(reponse, reverse("projet_kanban", args=[self.projet.pk]))

    # ---- Avec les données de A2 (simulées, noms du contrat) ----

    def _requete(self, utilisateur):
        requete = RequestFactory().get("/")
        requete.user = utilisateur
        return requete

    def test_fiche_avec_les_donnees_de_A2(self):
        sous = Tache.objects.create(projet=self.projet, nom_tache="Écran Demandes", tache_parente=self.tache, heures_estimees=6)
        affectation = self.tache.affectations.get()
        html = render_to_string("projets/tache_detail.html", {
            "tache": self.tache,
            "projet": self.projet,
            "peut_modifier": True,
            "acces_projet": True,
            "parent_visible": self.parent,
            "chemin": [self.parent], "sous_taches": [sous], "affectations": [affectation],
            "heures_saisies": Decimal("15.5"),
        }, request=self._requete(self.gestionnaire))
        self.assertIn("Écran Demandes", html)
        self.assertIn("Julien Zongo", html)
        self.assertIn("15,5 h", html)
        self.assertIn("· 55 %", html)  # 15,5 h sur 28 h

    def test_affectation_avec_les_donnees_de_A2(self):
        autre = Utilisateur.objects.create_user(
            "abdoul.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Abdoul", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR),
        )
        html = render_to_string("projets/tache_affectations.html", {
            "tache": self.tache, "projet": self.projet,
            "affectations": [self.tache.affectations.get()], "developpeurs_disponibles": [autre],
        }, request=self._requete(self.gestionnaire))
        self.assertIn('name="action" value="retirer"', html)
        self.assertIn(f'name="utilisateur" value="{self.julien.pk}"', html)
        self.assertIn('name="action" value="affecter"', html)
        self.assertIn(f'<option value="{autre.pk}">Abdoul Zongo</option>', html)

    def test_formulaire_avec_erreurs_de_A2(self):
        # Formulaire de remplacement aux champs du contrat, en attendant le vrai formulaire de A2.
        class FormulaireTache(forms.Form):
            nom_tache = forms.CharField(label="Nom de la tâche", error_messages={"required": "Indiquez le nom de la tâche."})
            description = forms.CharField(required=False)
            heures_estimees = forms.DecimalField(min_value=0, required=False)
            date_echeance = forms.DateField(required=False)
            statut_tache = forms.CharField(required=False)

        formulaire = FormulaireTache(data={"nom_tache": "", "heures_estimees": "-2", "statut_tache": "ACTIVE"})
        self.assertFalse(formulaire.is_valid())
        html = render_to_string("projets/tache_creer.html", {"projet": self.projet, "parent": None, "form": formulaire},
                                request=self._requete(self.gestionnaire))
        self.assertIn("La tâche n'a pas été créée.", html)
        self.assertIn("Indiquez le nom de la tâche.", html)
        self.assertIn('value="-2"', html)  # la valeur saisie est réaffichée
        self.assertIn('value="ACTIVE" checked', html)  # le statut choisi est conservé
