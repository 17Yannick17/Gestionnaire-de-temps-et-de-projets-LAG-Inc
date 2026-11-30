"""
Tests de la carte A3 (Sprint 4) : feuille de temps (grille, enregistrement, soumission) et approbations
(listes, détail, approbation, refus), branchées sur les services de Yannick (temps/services.py).
Les droits d'accès sont testés par la carte A1 (temps/tests_acces.py).
"""

from datetime import date, datetime
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Role, Utilisateur
from projets.models import Affectation, Projet, Tache

from . import services
from .models import FeuilleTemps, SaisieTemps

MOT_DE_PASSE_TEST = "motdepasse-test-S4-A3"
ANNEE, SEMAINE = 2026, 47
LUNDI, MARDI = date(2026, 11, 16), date(2026, 11, 17)


def champ(prefixe, tache, jour):
    return f"{prefixe}-{tache.pk}-{jour.isoformat()}"


def moment(jour, heure):
    return timezone.make_aware(datetime(2026, 11, jour, heure))


class BaseVuesTemps(TestCase):
    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code, prenom, nom):
            return Utilisateur.objects.create_user(
                courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom, role=Role.objects.get(code_role=code),
            )

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina", "Tremblay")
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE, "Paul", "Roy")
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN, "Ada", "Admin")
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR, "Marie", "Côté")
        cls.leo = creer("leo@lag.example", Role.Code.DEVELOPPEUR, "Léo", "Bouchard")

        cls.portail = Projet.objects.create(code_projet="P-001", titre="Portail", gestionnaire=cls.gina)
        cls.intranet = Projet.objects.create(code_projet="P-002", titre="Intranet", gestionnaire=cls.gina)
        cls.mobile = Projet.objects.create(code_projet="P-003", titre="Mobile", gestionnaire=cls.paul)

        def tache(projet, nom):
            return Tache.objects.create(projet=projet, nom_tache=nom, statut_tache=Tache.Statut.ACTIVE)

        cls.roles = tache(cls.portail, "Rôles")
        cls.maquettes = tache(cls.intranet, "Maquettes")
        cls.cloturee = tache(cls.portail, "Analyse")          # sera terminée
        cls.retiree = tache(cls.portail, "Base de données")   # affectation sera retirée
        cls.autre = tache(cls.portail, "Déploiement")          # jamais affectée à Marie
        cls.ecran = tache(cls.mobile, "Écran mobile")
        for t in (cls.roles, cls.maquettes, cls.cloturee, cls.retiree):
            Affectation.objects.create(tache=t, utilisateur=cls.marie)
        Affectation.objects.create(tache=cls.ecran, utilisateur=cls.leo)

        cls.url_semaine = reverse("feuille_semaine", args=[ANNEE, SEMAINE])
        cls.url_soumettre = reverse("feuille_soumettre", args=[ANNEE, SEMAINE])

    def saisir(self, employe, tache, jour, heures, note="", annee=ANNEE, semaine=SEMAINE):
        """Enregistre des heures par le service de Yannick, comme le ferait le formulaire."""
        services.enregistrer_saisies(employe=employe, annee=annee, semaine=semaine,
                                     saisies=[{"tache": tache, "date": jour, "heures": heures, "note": note}])

    def feuille(self, employe, projet, semaine=SEMAINE):
        return FeuilleTemps.objects.get(employe=employe, projet=projet, annee=ANNEE, semaine_numero=semaine)

    def poser_statut(self, feuille, statut, **autres):
        # Statut posé directement en base : les passages d'un statut à l'autre sont testés par Y2.
        FeuilleTemps.objects.filter(pk=feuille.pk).update(statut=statut, **autres)

    def messages(self, reponse):
        return [str(m) for m in reponse.context["messages"]]


class FeuilleSemaineTests(BaseVuesTemps):
    def setUp(self):
        self.client.force_login(self.marie)

    def lignes(self, reponse):
        return {ligne.tache: ligne for ligne in reponse.context["lignes"]}

    def test_grille_d_une_semaine_vide(self):
        reponse = self.client.get(self.url_semaine)
        lignes = reponse.context["lignes"]
        # Tâches affectées et non terminées, par code de projet puis par nom.
        self.assertEqual([l.tache for l in lignes], [self.cloturee, self.retiree, self.roles, self.maquettes])
        self.assertTrue(all(l.modifiable for l in lignes))
        cases = lignes[2].cases
        self.assertEqual([c.date for c in cases][0::6], [LUNDI, date(2026, 11, 22)])
        self.assertEqual(cases[0].champ_heures, champ("h", self.roles, LUNDI))
        self.assertEqual(cases[0].champ_note, champ("n", self.roles, LUNDI))
        self.assertEqual(reponse.context["feuilles"], [])
        self.assertFalse(reponse.context["peut_soumettre"])
        self.assertEqual(reponse.context["total_semaine"], 0)

    def test_enregistrer_les_heures_de_deux_projets(self):
        reponse = self.client.post(self.url_semaine, {
            champ("h", self.roles, LUNDI): "7,5", champ("n", self.roles, LUNDI): "Écran des rôles",
            champ("h", self.maquettes, MARDI): "2", champ("n", self.maquettes, MARDI): "",
            champ("h", self.roles, MARDI): "",
        }, follow=True)
        self.assertRedirects(reponse, self.url_semaine)
        self.assertIn("Heures enregistrées.", self.messages(reponse))
        self.assertEqual(SaisieTemps.objects.get(tache=self.roles).heures_travaillees, Decimal("7.5"))
        self.assertEqual(self.feuille(self.marie, self.portail).statut, FeuilleTemps.Statut.BROUILLON)
        self.assertEqual(self.feuille(self.marie, self.intranet).statut, FeuilleTemps.Statut.BROUILLON)

        contexte = reponse.context
        self.assertEqual(contexte["totaux_jours"][:3], [Decimal("7.5"), Decimal("2"), Decimal("0")])
        self.assertEqual(contexte["total_semaine"], Decimal("9.5"))
        self.assertTrue(contexte["peut_soumettre"])
        roles = self.lignes(reponse)[self.roles]
        self.assertEqual((roles.cases[0].heures, roles.cases[0].note, roles.total), (Decimal("7.5"), "Écran des rôles", Decimal("7.5")))
        self.assertEqual([f.projet for f in contexte["feuilles"]], [self.portail, self.intranet])

    def test_vider_une_case_supprime_la_saisie(self):
        self.saisir(self.marie, self.roles, LUNDI, "3")
        self.client.post(self.url_semaine, {champ("h", self.roles, LUNDI): ""})
        self.assertFalse(SaisieTemps.objects.filter(tache=self.roles).exists())

    def test_erreur_n_enregistre_rien_et_reaffiche_la_saisie(self):
        reponse = self.client.post(self.url_semaine, {
            champ("h", self.roles, LUNDI): "5", champ("h", self.maquettes, LUNDI): "25",
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(SaisieTemps.objects.exists())
        self.assertIn("au plus égales à 24", " ".join(reponse.context["erreurs"]))
        self.assertContains(reponse, "Vos heures n'ont pas été enregistrées.")
        self.assertEqual(self.lignes(reponse)[self.maquettes].cases[0].heures, "25")
        self.assertContains(reponse, f'name="{champ("h", self.maquettes, LUNDI)}" value="25"')

    def test_plafond_de_24_heures_par_jour_tous_projets(self):
        reponse = self.client.post(self.url_semaine, {
            champ("h", self.roles, LUNDI): "15", champ("h", self.maquettes, LUNDI): "10",
        })
        self.assertIn("Le total ne peut pas dépasser 24 heures par jour, tous projets confondus.", reponse.context["erreurs"])
        self.assertFalse(SaisieTemps.objects.exists())

    def test_lignes_en_lecture_seule_tache_terminee_ou_affectation_retiree(self):
        self.saisir(self.marie, self.cloturee, LUNDI, "2")
        self.saisir(self.marie, self.retiree, LUNDI, "1")
        Tache.objects.filter(pk=self.cloturee.pk).update(statut_tache=Tache.Statut.TERMINEE)
        Affectation.objects.filter(tache=self.retiree, utilisateur=self.marie).update(est_active=False)

        lignes = self.lignes(self.client.get(self.url_semaine))
        self.assertFalse(lignes[self.cloturee].modifiable)  # gardée : elle a des heures cette semaine
        self.assertFalse(lignes[self.retiree].modifiable)
        self.assertTrue(lignes[self.roles].modifiable)

        # Un champ ajouté à la main pour une ligne en lecture seule est ignoré.
        self.client.post(self.url_semaine, {champ("h", self.cloturee, LUNDI): "8", champ("h", self.roles, LUNDI): "1"})
        self.assertEqual(SaisieTemps.objects.get(tache=self.cloturee).heures_travaillees, 2)
        self.assertEqual(SaisieTemps.objects.get(tache=self.roles).heures_travaillees, 1)

    def test_tache_jamais_affectee_absente(self):
        lignes = self.lignes(self.client.get(self.url_semaine))
        self.assertNotIn(self.autre, lignes)
        self.assertNotIn(self.ecran, lignes)

    def test_feuille_soumise_verrouille_seulement_son_projet(self):
        self.saisir(self.marie, self.roles, LUNDI, "4")
        self.poser_statut(self.feuille(self.marie, self.portail), FeuilleTemps.Statut.SOUMISE)
        lignes = self.lignes(self.client.get(self.url_semaine))
        self.assertFalse(lignes[self.roles].modifiable)
        self.assertTrue(lignes[self.maquettes].modifiable)

    def test_soumettre_la_semaine(self):
        self.saisir(self.marie, self.roles, LUNDI, "4")
        self.saisir(self.marie, self.maquettes, MARDI, "3")
        reponse = self.client.post(self.url_soumettre, follow=True)
        self.assertRedirects(reponse, self.url_semaine)
        self.assertIn("Semaine 47 soumise (P-001, P-002). Votre gestionnaire va la vérifier.", self.messages(reponse))
        for projet in (self.portail, self.intranet):
            self.assertEqual(self.feuille(self.marie, projet).statut, FeuilleTemps.Statut.SOUMISE)
        self.assertFalse(reponse.context["peut_soumettre"])

    def test_soumettre_sans_feuille(self):
        reponse = self.client.post(self.url_soumettre, follow=True)
        self.assertIn("Aucune feuille en brouillon ou refusée à soumettre.", self.messages(reponse))

    def test_feuille_refusee_redevient_modifiable(self):
        self.saisir(self.marie, self.roles, LUNDI, "4")
        self.poser_statut(self.feuille(self.marie, self.portail), FeuilleTemps.Statut.REFUSEE,
                          approbateur=self.gina, date_decision=moment(20, 9), commentaire_refus="Notes manquantes")
        reponse = self.client.get(self.url_semaine)
        self.assertTrue(self.lignes(reponse)[self.roles].modifiable)
        self.assertTrue(reponse.context["peut_soumettre"])
        self.assertContains(reponse, "Motif : « Notes manquantes »")


class ApprobationsTests(BaseVuesTemps):
    def setUp(self):
        # Semaine 47 : Marie sur P-001 (soumise jeudi) et P-002 (soumise mercredi), Léo sur P-003 (projet de Paul).
        self.saisir(self.marie, self.roles, LUNDI, "7.5", "Écran")
        self.saisir(self.marie, self.roles, MARDI, "2")
        self.saisir(self.marie, self.maquettes, MARDI, "3")
        self.saisir(self.leo, self.ecran, LUNDI, "6")
        self.portail_47 = self.feuille(self.marie, self.portail)
        self.intranet_47 = self.feuille(self.marie, self.intranet)
        self.mobile_47 = self.feuille(self.leo, self.mobile)
        self.poser_statut(self.portail_47, FeuilleTemps.Statut.SOUMISE, date_soumission=moment(19, 16))
        self.poser_statut(self.intranet_47, FeuilleTemps.Statut.SOUMISE, date_soumission=moment(18, 16))
        self.poser_statut(self.mobile_47, FeuilleTemps.Statut.SOUMISE, date_soumission=moment(17, 16))
        # Semaines 45 et 46 : déjà traitées.
        self.saisir(self.marie, self.roles, date(2026, 11, 2), "1", semaine=45)
        self.saisir(self.marie, self.roles, date(2026, 11, 9), "1", semaine=46)
        self.refusee_45 = self.feuille(self.marie, self.portail, semaine=45)
        self.approuvee_46 = self.feuille(self.marie, self.portail, semaine=46)
        self.poser_statut(self.refusee_45, FeuilleTemps.Statut.REFUSEE, approbateur=self.gina, date_decision=moment(20, 9),
                          commentaire_refus="Notes manquantes")
        self.poser_statut(self.approuvee_46, FeuilleTemps.Statut.APPROUVEE, approbateur=self.gina, date_decision=moment(16, 9))
        self.client.force_login(self.gina)

    def test_listes_du_perimetre_du_gestionnaire(self):
        contexte = self.client.get(reverse("approbations")).context
        # À traiter : les plus anciennes d'abord ; traitées : les plus récentes d'abord ; rien du projet de Paul.
        self.assertEqual(contexte["a_traiter"], [self.intranet_47, self.portail_47])
        self.assertEqual(contexte["traitees"], [self.refusee_45, self.approuvee_46])
        self.assertEqual(contexte["a_traiter"][1].total_heures, Decimal("9.5"))

    def test_l_admin_voit_tout(self):
        self.client.force_login(self.admin)
        contexte = self.client.get(reverse("approbations")).context
        self.assertEqual(contexte["a_traiter"], [self.mobile_47, self.intranet_47, self.portail_47])

    def test_detail_avec_les_saisies_et_le_total(self):
        reponse = self.client.get(reverse("feuille_detail", args=[self.portail_47.pk]))
        saisies = reponse.context["saisies"]
        self.assertEqual([(s.date_saisie, s.heures_travaillees) for s in saisies], [(LUNDI, Decimal("7.5")), (MARDI, 2)])
        self.assertEqual(reponse.context["total_heures"], Decimal("9.5"))
        self.assertTrue(reponse.context["peut_decider"])
        self.assertContains(reponse, "Écran")

    def test_approuver(self):
        reponse = self.client.post(reverse("feuille_approuver", args=[self.portail_47.pk]), follow=True)
        # PNG 37 : la feuille approuvée reste affichée, verrouillée, sans les boutons de décision.
        self.assertRedirects(reponse, reverse("feuille_detail", args=[self.portail_47.pk]))
        self.portail_47.refresh_from_db()
        self.assertEqual((self.portail_47.statut, self.portail_47.approbateur), (FeuilleTemps.Statut.APPROUVEE, self.gina))
        self.assertIn("Feuille de Marie Côté (P-001, semaine 47) approuvée.", self.messages(reponse))
        self.assertEqual(reponse.context["feuille"], self.portail_47)
        self.assertFalse(reponse.context["peut_decider"])
        self.assertContains(reponse, "<strong>Feuille verrouillée.</strong> Approuvée par Gina Tremblay")
        self.assertNotContains(reponse, "Approuver et verrouiller</button>")
        # L'autre feuille de Marie (P-002), encore à réviser, est proposée par un lien : elle ne remplace plus la feuille approuvée.
        self.assertContains(reponse, f'href="{reverse("feuille_detail", args=[self.intranet_47.pk])}">Feuille suivante à réviser : Marie Côté · P-002')

    def test_derniere_feuille_de_la_semaine_sans_lien_suivant(self):
        self.client.post(reverse("feuille_approuver", args=[self.intranet_47.pk]))
        reponse = self.client.post(reverse("feuille_approuver", args=[self.portail_47.pk]), follow=True)
        self.assertContains(reponse, "<strong>Feuille verrouillée.</strong>")
        self.assertNotContains(reponse, "Feuille suivante à réviser")

    def test_approuver_une_feuille_deja_traitee(self):
        url = reverse("feuille_approuver", args=[self.approuvee_46.pk])
        reponse = self.client.post(url, follow=True)
        self.assertRedirects(reponse, reverse("feuille_detail", args=[self.approuvee_46.pk]))
        self.assertIn("Seule une feuille soumise peut être approuvée.", self.messages(reponse))

    def test_refuser_avec_un_motif(self):
        reponse = self.client.post(reverse("feuille_refuser", args=[self.portail_47.pk]),
                                   {"motif": "  Il manque la note du mardi.  "}, follow=True)
        # La feuille refusée reste affichée, avec son motif.
        self.assertRedirects(reponse, reverse("feuille_detail", args=[self.portail_47.pk]))
        self.assertContains(reponse, "Motif : « Il manque la note du mardi. »")
        self.assertNotContains(reponse, "Envoyer le refus</button>")
        self.portail_47.refresh_from_db()
        self.assertEqual(self.portail_47.statut, FeuilleTemps.Statut.REFUSEE)
        self.assertEqual(self.portail_47.commentaire_refus, "Il manque la note du mardi.")
        self.assertIn("Feuille de Marie Côté (P-001, semaine 47) refusée. Le développeur verra votre motif.",
                      self.messages(reponse))

    def test_refuser_sans_motif(self):
        url_detail = reverse("feuille_detail", args=[self.portail_47.pk])
        reponse = self.client.post(reverse("feuille_refuser", args=[self.portail_47.pk]), {"motif": "   "})
        self.assertRedirects(reponse, f"{url_detail}#refus", fetch_redirect_response=False)
        self.portail_47.refresh_from_db()
        self.assertEqual(self.portail_47.statut, FeuilleTemps.Statut.SOUMISE)
        self.assertIn("Le motif du refus est obligatoire.", self.messages(self.client.get(url_detail)))
