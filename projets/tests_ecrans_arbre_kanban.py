"""
Tests des écrans de la carte J2 (Sprint 4) : Arborescence et Kanban.
Contrat : docs/sprint4/contrat_ecrans.md. Les gabarits fonctionnent avec les données de A1 (aujourd'hui)
et avec celles de A2 (plus tard), simulées ici avec les noms du contrat.
"""

from decimal import Decimal
from types import SimpleNamespace

from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-J2"


def noeud(tache, niveau, estime, saisi, enfants=()):
    return SimpleNamespace(tache=tache, niveau=niveau, heures_estimees=Decimal(estime), heures_saisies=Decimal(saisi), enfants=list(enfants))


class EcransArbreKanbanTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gestionnaire = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST, first_name="Mickael", last_name="Brassard",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE),
        )
        cls.autre_gestionnaire = Utilisateur.objects.create_user(
            "luis.andre@lag.example", MOT_DE_PASSE_TEST, first_name="Luis", last_name="André",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE),
        )
        cls.projet = Projet.objects.create(code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.gestionnaire,
                                           heures_estimees_totales=240)
        cls.lot = Tache.objects.create(projet=cls.projet, nom_tache="Développement", heures_estimees=80, statut_tache="ACTIVE")
        cls.roles = Tache.objects.create(projet=cls.projet, nom_tache="Gestion des rôles", tache_parente=cls.lot,
                                         heures_estimees=28, statut_tache="EN_REVISION")
        cls.ecran = Tache.objects.create(projet=cls.projet, nom_tache="Écran Demandes", tache_parente=cls.roles,
                                         heures_estimees=6, statut_tache="TERMINEE")

    def _requete(self, utilisateur, chemin="/"):
        requete = RequestFactory().get(chemin)
        requete.user = utilisateur
        return requete

    # ---- Avec les vues branchées par A2 ----

    def test_arborescence_reliee_aux_taches(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("projet_arborescence", args=[self.projet.pk]))
        self.assertTemplateUsed(reponse, "projets/arborescence.html")
        self.assertContains(reponse, "1.1.1 Écran Demandes</a>")
        self.assertContains(reponse, reverse("tache_creer", args=[self.projet.pk]))

    def test_kanban_relie_aux_taches(self):
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("projet_kanban", args=[self.projet.pk]))
        self.assertTemplateUsed(reponse, "projets/kanban.html")
        self.assertContains(reponse, 'class="lag-kanban__colonne ', count=4)
        self.assertContains(reponse, reverse("tache_statut", args=[self.ecran.pk]))

    def test_lecture_seule_pour_un_autre_gestionnaire(self):
        self.client.force_login(self.autre_gestionnaire)
        reponse = self.client.get(reverse("projet_kanban", args=[self.projet.pk]))
        self.assertContains(reponse, "Lecture seule")
        self.assertNotContains(reponse, "+ Créer une tâche")

    # ---- Avec les données de A2 (simulées, noms du contrat) ----

    def _arbre(self):
        return [noeud(self.lot, 0, "80", "92.5", [noeud(self.roles, 1, "28", "33", [noeud(self.ecran, 2, "6", "4")])])]

    def test_arborescence_recursive_avec_A2(self):
        html = render_to_string("projets/arborescence.html", {
            "projet": self.projet, "peut_modifier": True, "arbre": self._arbre(), "total_saisi": Decimal("92.5"),
        }, request=self._requete(self.gestionnaire))
        for nom in ("Développement", "Gestion des rôles", "Écran Demandes"):
            self.assertIn(nom, html)
        # Le petit-enfant connaît ses deux ancêtres : replier « Développement » le cache aussi.
        self.assertIn(f'data-noeud="t{self.ecran.pk}" data-ancetres=" t{self.lot.pk} t{self.roles.pk}"', html)
        self.assertIn("--niveau: 2", html)
        self.assertIn("Dépassement", html)  # 92,5 h saisies sur 80 h estimées
        self.assertIn("Fermée", html)       # la tâche terminée
        self.assertIn("39 %", html)         # 92,5 h sur un budget de 240 h
        # Maquette 26 : numéros WBS, estimé des parentes = somme des sous-tâches, colonne Affectés, boutons du projet.
        self.assertIn("1 · Développement</a>", html)
        self.assertIn("1.1.1 Écran Demandes</a>", html)
        self.assertIn("Voir les sous-tâches", html)
        self.assertIn('<td class="lag-arbre__nombre">6&nbsp;h</td>', html)  # « Gestion des rôles » : 6 h de sa sous-tâche
        self.assertIn("Modifier le projet", html)
        self.assertIn("Enregistrer comme modèle", html)
        # Pas de « + Sous-tâche » sur une tâche terminée.
        self.assertNotIn(f"?parent={self.ecran.pk}", html)
        self.assertIn(f"?parent={self.roles.pk}", html)

    def test_arborescence_vide_avec_A2(self):
        html = render_to_string("projets/arborescence.html", {"projet": self.projet, "peut_modifier": True, "arbre": [], "total_saisi": 0},
                                request=self._requete(self.gestionnaire))
        self.assertIn("Aucune tâche dans ce projet", html)

    def _colonnes(self):
        # Pour le Kanban, « Écran Demandes » devient une sœur de « Gestion des rôles » sous le lot :
        # le tableau montre alors deux tâches de dernier niveau (1.1 et 1.2) et cache le lot (1).
        Tache.objects.filter(pk=self.ecran.pk).update(tache_parente=self.lot)
        self.ecran.tache_parente = self.lot
        libelles = [("EN_ATTENTE", "En attente"), ("ACTIVE", "Active"), ("EN_REVISION", "En révision"), ("TERMINEE", "Terminée")]
        par_statut = {code: [t for t in (self.lot, self.roles, self.ecran) if t.statut_tache == code] for code, _ in libelles}
        return [SimpleNamespace(code=code, libelle=libelle, taches=par_statut[code]) for code, libelle in libelles]

    def test_kanban_avec_A2(self):
        chemin = reverse("projet_kanban", args=[self.projet.pk])
        html = render_to_string("projets/kanban.html", {"projet": self.projet, "peut_modifier": True, "colonnes": self._colonnes()},
                                request=self._requete(self.gestionnaire, chemin))
        self.assertEqual(html.count('class="lag-kanban__colonne '), 4)
        self.assertIn("Aucune tâche dans cette colonne.", html)
        # Ordre de la maquette 41 : Active d'abord, même si la vue envoie En attente en premier.
        self.assertLess(html.index('id="colonne-ACTIVE"'), html.index('id="colonne-EN_ATTENTE"'))
        self.assertIn(reverse("tache_statut", args=[self.roles.pk]), html)
        self.assertIn('<option value="EN_REVISION" selected>En révision</option>', html)
        self.assertIn(f'name="next" value="{chemin}"', html)
        self.assertIn("Sortable.min.js", html)

    def test_kanban_lecture_seule_avec_A2(self):
        html = render_to_string("projets/kanban.html", {"projet": self.projet, "peut_modifier": False, "colonnes": self._colonnes()},
                                request=self._requete(self.autre_gestionnaire))
        self.assertIn("Gestion des rôles", html)
        self.assertNotIn("lag-kanban__deplacer", html)
        self.assertNotIn("Sortable.min.js", html)

    def test_kanban_comme_la_maquette(self):
        """Écran 41 : bascule de vue, filtres, heures réelles sur estimées, personnes affectées, dépassement."""
        developpeur = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR),
        )
        Affectation.objects.create(utilisateur=developpeur, tache=self.roles, est_active=True)
        self.roles.heures_saisies = Decimal("33")  # comme une annotation de la vue A2
        html = render_to_string("projets/kanban.html", {"projet": self.projet, "peut_modifier": True, "colonnes": self._colonnes()},
                                request=self._requete(self.gestionnaire))
        self.assertIn('aria-current="page">Kanban</a>', html)
        self.assertIn(reverse("projet_arborescence", args=[self.projet.pk]), html)
        self.assertIn('data-filtre="EN_REVISION"', html)
        self.assertIn("Réinitialiser les filtres", html)
        self.assertIn("2 tâches · 33 / 240 h", html)
        # Numéros WBS et lots calculés depuis l'arborescence ; le lot lui-même n'est pas une carte.
        self.assertIn('<span class="lag-kanban__code">1.1</span><span class="lag-kanban__lot">Lot 1</span>', html)
        self.assertIn('<span class="lag-kanban__code">1.2</span>', html)
        self.assertNotIn(f'data-tache="{self.lot.pk}"', html)
        self.assertIn("33 / 28 h", html)
        self.assertIn("+5 h", html)
        self.assertIn("Julien Z.", html)
        self.assertIn(">JZ<", html)
        self.assertIn("Non affectée", html)
        self.assertIn("Fermée", html)
        # « Projets » est l'onglet courant (maquette 41).
        self.client.force_login(self.gestionnaire)
        reponse = self.client.get(reverse("projet_kanban", args=[self.projet.pk]))
        self.assertContains(reponse, f'<a class="lag-onglet lag-onglet--actif" href="{reverse("projets_liste")}" aria-current="page">Projets</a>')

    def test_kanban_lecture_seule_le_dit(self):
        html = render_to_string("projets/kanban.html", {"projet": self.projet, "peut_modifier": False, "colonnes": self._colonnes()},
                                request=self._requete(self.autre_gestionnaire))
        self.assertIn("Lecture seule", html)
        self.assertNotIn("+ Créer une tâche", html)
