"""
Tests de la carte A2 (Sprint 4) : création de tâche, fiche, affectations, changement de statut,
arborescence et Kanban branchés sur les services de Yannick (projets/services.py).
Les droits d'accès sont testés par la carte A1 (projets/tests_acces_taches.py).
"""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-S4-A2"


class VuesTachesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code, prenom, nom, actif=True):
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom, is_active=actif,
                role=Role.objects.get(code_role=code),
            )

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina", "Tremblay")      # gestionnaire du projet
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE, "Paul", "Roy")           # autre gestionnaire
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR, "Marie", "Côté")        # affectée à « Rôles »
        cls.leo = creer("leo@lag.example", Role.Code.DEVELOPPEUR, "Léo", "Bouchard")          # pas encore affecté
        cls.ana = creer("ana@lag.example", Role.Code.DEVELOPPEUR, "Ana", "Gagnon", actif=False)  # compte inactif

        cls.projet = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina,
                                           heures_estimees_totales=100)
        cls.autre_projet = Projet.objects.create(code_projet="P-002", titre="Mobile", gestionnaire=cls.paul)

        # Développement > Rôles > Écran, plus une tâche « Tests » sans sous-tâche.
        cls.dev = Tache.objects.create(projet=cls.projet, nom_tache="Développement", heures_estimees=40,
                                       statut_tache=Tache.Statut.ACTIVE)
        cls.roles = Tache.objects.create(projet=cls.projet, nom_tache="Rôles", tache_parente=cls.dev, heures_estimees=20,
                                         statut_tache=Tache.Statut.ACTIVE, date_echeance=date(2026, 12, 10))
        cls.ecran = Tache.objects.create(projet=cls.projet, nom_tache="Écran", tache_parente=cls.roles, heures_estimees=6,
                                         statut_tache=Tache.Statut.ACTIVE)
        cls.tests = Tache.objects.create(projet=cls.projet, nom_tache="Tests", heures_estimees=10,
                                         statut_tache=Tache.Statut.ACTIVE, date_echeance=date(2026, 12, 1))

        Affectation.objects.create(tache=cls.roles, utilisateur=cls.marie)
        Affectation.objects.create(tache=cls.ecran, utilisateur=cls.marie)

        # Heures : 5 h sur « Rôles » et 3 h sur « Écran », saisies avant que « Écran » soit terminée (US-16).
        feuille = FeuilleTemps.objects.create(employe=cls.marie, projet=cls.projet, annee=2026, semaine_numero=47)
        SaisieTemps.objects.create(feuille=feuille, tache=cls.roles, date_saisie=date(2026, 11, 16), heures_travaillees=5)
        SaisieTemps.objects.create(feuille=feuille, tache=cls.ecran, date_saisie=date(2026, 11, 17), heures_travaillees=3)
        Tache.objects.filter(pk=cls.ecran.pk).update(statut_tache=Tache.Statut.TERMINEE)
        cls.ecran.refresh_from_db()

        cls.url_creer = reverse("tache_creer", args=[cls.projet.pk])
        cls.url_affectations = reverse("tache_affectations", args=[cls.roles.pk])
        cls.url_kanban = reverse("projet_kanban", args=[cls.projet.pk])

    def setUp(self):
        self.client.force_login(self.gina)

    def messages(self, reponse):
        return [str(m) for m in reponse.context["messages"]]

    # ---- Nouvelle tâche (US-10, US-14) ----

    def test_creer_une_tache_puis_aller_sur_sa_fiche(self):
        reponse = self.client.post(self.url_creer, {
            "nom_tache": "Maquettes", "description": "Écrans principaux", "heures_estimees": "12.5",
            "date_echeance": "2026-12-15", "statut_tache": "EN_ATTENTE",
        }, follow=True)
        tache = Tache.objects.get(nom_tache="Maquettes")
        self.assertRedirects(reponse, reverse("tache_detail", args=[tache.pk]))
        self.assertEqual((tache.projet, tache.tache_parente), (self.projet, None))
        self.assertEqual(tache.heures_estimees, Decimal("12.5"))
        self.assertEqual(tache.date_echeance, date(2026, 12, 15))
        self.assertEqual(tache.statut_tache, Tache.Statut.EN_ATTENTE)
        self.assertIn("Tâche « Maquettes » créée.", self.messages(reponse))

    def test_creer_une_sous_tache_avec_le_statut_choisi(self):
        self.client.post(f"{self.url_creer}?parent={self.roles.pk}", {"nom_tache": "Écran Demandes", "statut_tache": "ACTIVE"})
        tache = Tache.objects.get(nom_tache="Écran Demandes")
        self.assertEqual(tache.tache_parente, self.roles)
        self.assertEqual(tache.statut_tache, Tache.Statut.ACTIVE)

    def test_champs_laisses_vides_prennent_les_valeurs_proposees(self):
        self.client.post(self.url_creer, {"nom_tache": "Déploiement", "heures_estimees": ""})
        tache = Tache.objects.get(nom_tache="Déploiement")
        self.assertEqual(tache.heures_estimees, 0)
        self.assertEqual(tache.statut_tache, Tache.Statut.EN_ATTENTE)

    def test_formulaire_invalide_ne_cree_rien_et_reaffiche_les_valeurs(self):
        avant = Tache.objects.count()
        reponse = self.client.post(self.url_creer, {"nom_tache": "  ", "heures_estimees": "-2", "statut_tache": "ACTIVE"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(Tache.objects.count(), avant)
        self.assertContains(reponse, "La tâche n'a pas été créée.")
        self.assertContains(reponse, "Indiquez le nom de la tâche.")
        self.assertContains(reponse, "Les heures estimées ne peuvent pas être négatives.")
        self.assertContains(reponse, 'value="-2"')
        self.assertContains(reponse, 'value="ACTIVE" checked')

    def test_statut_inconnu_refuse(self):
        reponse = self.client.post(self.url_creer, {"nom_tache": "Audit", "statut_tache": "FINIE"})
        self.assertContains(reponse, "Choisissez un des quatre statuts.")
        self.assertFalse(Tache.objects.filter(nom_tache="Audit").exists())

    def test_envoi_truque_ne_change_ni_le_projet_ni_la_parente(self):
        self.client.post(self.url_creer, {
            "nom_tache": "Piège", "projet": self.autre_projet.pk, "tache_parente": self.roles.pk,
        })
        tache = Tache.objects.get(nom_tache="Piège")
        self.assertEqual((tache.projet, tache.tache_parente), (self.projet, None))

    def test_autre_gestionnaire_ne_cree_rien(self):
        self.client.force_login(self.paul)
        reponse = self.client.post(self.url_creer, {"nom_tache": "Intrus"})
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(Tache.objects.filter(nom_tache="Intrus").exists())

    # ---- Fiche d'une tâche (US-12, US-18, US-46) ----

    def test_fiche_avec_chemin_sous_taches_affectations_et_heures(self):
        reponse = self.client.get(reverse("tache_detail", args=[self.roles.pk]))
        contexte = reponse.context
        self.assertEqual(contexte["chemin"], [self.dev])
        self.assertEqual(contexte["sous_taches"], [self.ecran])
        self.assertEqual([a.utilisateur for a in contexte["affectations"]], [self.marie])
        self.assertEqual(contexte["heures_saisies"], Decimal("8"))  # 5 h sur la tâche + 3 h sur sa sous-tâche
        self.assertEqual(contexte["statuts"], Tache.Statut.choices)
        self.assertContains(reponse, "Marie Côté")

    def test_fiche_d_une_tache_de_premier_niveau(self):
        reponse = self.client.get(reverse("tache_detail", args=[self.tests.pk]))
        self.assertEqual(reponse.context["chemin"], [])
        self.assertEqual(reponse.context["sous_taches"], [])
        self.assertEqual(reponse.context["heures_saisies"], 0)

    def test_fiche_ne_montre_pas_une_affectation_retiree(self):
        Affectation.objects.create(tache=self.roles, utilisateur=self.leo, est_active=False)
        reponse = self.client.get(reverse("tache_detail", args=[self.roles.pk]))
        self.assertEqual([a.utilisateur for a in reponse.context["affectations"]], [self.marie])

    def test_developpeur_ne_voit_pas_parent_non_affecte(self):
        self.client.force_login(self.marie)

        reponse = self.client.get(
            reverse("tache_detail", args=[self.roles.pk])
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["parent_visible"])
        self.assertEqual(reponse.context["chemin"], [])
        self.assertNotContains(reponse, self.dev.nom_tache)
        self.assertNotContains(
            reponse,
            reverse("tache_detail", args=[self.dev.pk])
        )

    def test_developpeur_voit_sous_tache_affectee(self):
        self.client.force_login(self.marie)

        reponse = self.client.get(
            reverse("tache_detail", args=[self.roles.pk])
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.context["sous_taches"], [self.ecran]
        )
        self.assertEqual(
            reponse.context["heures_saisies"], Decimal("8")
        )
        self.assertContains(reponse, self.ecran.nom_tache)

    def test_developpeur_ne_voit_pas_sous_tache_retiree(self):
        Affectation.objects.filter(
            tache=self.ecran,
            utilisateur=self.marie
        ).update(est_active=False)

        self.client.force_login(self.marie)

        reponse = self.client.get(
            reverse("tache_detail", args=[self.roles.pk])
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["sous_taches"], [])
        self.assertEqual(
            reponse.context["heures_saisies"], Decimal("5")
        )
        self.assertNotContains(reponse, self.ecran.nom_tache)
        self.assertNotContains(
            reponse,
            reverse("tache_detail", args=[self.ecran.pk])
        )

        reponse_interdite = self.client.get(
            reverse("tache_detail", args=[self.ecran.pk])
        )
        self.assertEqual(reponse_interdite.status_code, 403)

    def test_developpeur_voit_parent_affecte(self):
        Affectation.objects.create(
            tache=self.dev,
            utilisateur=self.marie,
            est_active=True
        )

        self.client.force_login(self.marie)

        reponse = self.client.get(
            reverse("tache_detail", args=[self.roles.pk])
        )

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.context["parent_visible"], self.dev
        )
        self.assertContains(reponse, self.dev.nom_tache)

    def test_gestionnaires_conservent_la_visibilite(self):
        for utilisateur in (self.gina, self.paul):
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)

                reponse = self.client.get(
                    reverse("tache_detail", args=[self.roles.pk])
                )

                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(
                    reponse.context["parent_visible"], self.dev
                )
                self.assertEqual(
                    reponse.context["sous_taches"], [self.ecran]
                )
                self.assertEqual(
                    reponse.context["heures_saisies"], Decimal("8")
                )

    # ---- Affectation des développeurs (US-17, US-18) ----

    def test_developpeurs_disponibles(self):
        reponse = self.client.get(self.url_affectations)
        # Ni Marie (déjà affectée), ni Ana (inactive), ni les gestionnaires.
        self.assertEqual(list(reponse.context["developpeurs_disponibles"]), [self.leo])

    def test_affecter_un_developpeur(self):
        reponse = self.client.post(self.url_affectations, {"action": "affecter", "utilisateur": self.leo.pk}, follow=True)
        self.assertRedirects(reponse, self.url_affectations)
        self.assertTrue(Affectation.objects.get(tache=self.roles, utilisateur=self.leo).est_active)
        self.assertIn("Léo Bouchard est affecté à la tâche.", self.messages(reponse))

    def test_retirer_garde_l_affectation_et_les_heures(self):
        self.client.post(self.url_affectations, {"action": "retirer", "utilisateur": self.marie.pk})
        affectation = Affectation.objects.get(tache=self.roles, utilisateur=self.marie)
        self.assertFalse(affectation.est_active)
        self.assertEqual(SaisieTemps.objects.filter(tache=self.roles).count(), 1)

    def test_reaffecter_un_developpeur_retire(self):
        self.client.post(self.url_affectations, {"action": "retirer", "utilisateur": self.marie.pk})
        self.client.post(self.url_affectations, {"action": "affecter", "utilisateur": self.marie.pk})
        self.assertEqual(Affectation.objects.filter(tache=self.roles, utilisateur=self.marie, est_active=True).count(), 1)

    def test_affectations_refusees(self):
        cas = {
            "gestionnaire": ({"action": "affecter", "utilisateur": self.paul.pk}, "L'utilisateur doit être un développeur actif."),
            "compte inactif": ({"action": "affecter", "utilisateur": self.ana.pk}, "L'utilisateur doit être un développeur actif."),
            "pas affecté": ({"action": "retirer", "utilisateur": self.leo.pk}, "Ce développeur n'est pas affecté à cette tâche."),
            "action inconnue": ({"action": "supprimer", "utilisateur": self.leo.pk}, "Demande invalide"),
            "sans compte": ({"action": "affecter"}, "Demande invalide"),
        }
        for nom, (donnees, message) in cas.items():
            with self.subTest(nom):
                reponse = self.client.post(self.url_affectations, donnees, follow=True)
                self.assertTrue(any(message in m for m in self.messages(reponse)), self.messages(reponse))
        self.assertEqual(Affectation.objects.filter(tache=self.roles, est_active=True).count(), 1)

    def test_tache_terminee_ne_recoit_plus_d_affectation(self):
        url = reverse("tache_affectations", args=[self.ecran.pk])
        reponse = self.client.post(url, {"action": "affecter", "utilisateur": self.leo.pk}, follow=True)
        self.assertFalse(Affectation.objects.filter(tache=self.ecran, utilisateur=self.leo).exists())
        self.assertIn("Cette tâche est terminée : elle ne peut plus recevoir de nouvelle affectation.", self.messages(reponse))

    # ---- Changement de statut (US-15) ----

    def test_changer_le_statut_depuis_le_kanban(self):
        reponse = self.client.post(reverse("tache_statut", args=[self.tests.pk]),
                                   {"statut": "EN_REVISION", "next": self.url_kanban}, follow=True)
        self.assertRedirects(reponse, self.url_kanban)
        self.tests.refresh_from_db()
        self.assertEqual(self.tests.statut_tache, Tache.Statut.EN_REVISION)
        self.assertIn("Statut de « Tests » : En révision.", self.messages(reponse))

    def test_statut_inconnu_ne_change_rien(self):
        reponse = self.client.post(reverse("tache_statut", args=[self.tests.pk]), {"statut": "FINIE"}, follow=True)
        self.assertRedirects(reponse, reverse("tache_detail", args=[self.tests.pk]))
        self.tests.refresh_from_db()
        self.assertEqual(self.tests.statut_tache, Tache.Statut.ACTIVE)
        self.assertIn("Le statut demandé est invalide.", self.messages(reponse))

    # ---- Arborescence (US-11, US-28) ----

    def test_arborescence(self):
        reponse = self.client.get(reverse("projet_arborescence", args=[self.projet.pk]))
        arbre = reponse.context["arbre"]
        self.assertEqual([n.tache for n in arbre], [self.dev, self.tests])
        roles = arbre[0].enfants[0]
        self.assertEqual((roles.tache, roles.niveau, roles.enfants[0].tache), (self.roles, 1, self.ecran))
        self.assertEqual(arbre[0].heures_saisies, Decimal("8"))  # sans double comptage
        self.assertEqual(reponse.context["total_saisi"], Decimal("8"))
        self.assertContains(reponse, "Écran")

    def test_arborescence_d_un_projet_sans_tache(self):
        self.client.force_login(self.paul)
        reponse = self.client.get(reverse("projet_arborescence", args=[self.autre_projet.pk]))
        self.assertEqual(reponse.context["arbre"], [])
        self.assertContains(reponse, "Aucune tâche dans ce projet")

    # ---- Kanban (US-25) ----

    def test_kanban_quatre_colonnes_dans_l_ordre_du_contrat(self):
        colonnes = self.client.get(self.url_kanban).context["colonnes"]
        self.assertEqual([c.code for c in colonnes], ["EN_ATTENTE", "ACTIVE", "EN_REVISION", "TERMINEE"])
        self.assertEqual([c.libelle for c in colonnes], ["En attente", "Active", "En révision", "Terminée"])
        par_code = {c.code: c.taches for c in colonnes}
        # Triées par échéance (sans échéance à la fin), puis par nom.
        self.assertEqual(par_code["ACTIVE"], [self.tests, self.roles, self.dev])
        self.assertEqual(par_code["TERMINEE"], [self.ecran])
        self.assertEqual(par_code["EN_ATTENTE"], [])

    def test_kanban_fournit_les_heures_et_les_affectations(self):
        colonnes = self.client.get(self.url_kanban).context["colonnes"]
        roles = next(t for c in colonnes for t in c.taches if t.pk == self.roles.pk)
        self.assertEqual(roles.heures_saisies, Decimal("5"))  # heures de la tâche elle-même
        self.assertEqual([a.utilisateur for a in roles.affectations.all()], [self.marie])

    def test_kanban_en_lecture_seule_pour_un_autre_gestionnaire(self):
        self.client.force_login(self.paul)
        reponse = self.client.get(self.url_kanban)
        self.assertEqual(len(reponse.context["colonnes"]), 4)
        self.assertFalse(reponse.context["peut_modifier"])
        self.assertNotContains(reponse, "lag-kanban__deplacer")
