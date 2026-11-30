"""
Tests de la carte A3 (Sprint 5) : modifier ou supprimer un projet, modifier une tâche, modèles de projets
et Nouveau projet à partir d'un modèle. Les vues sont branchées sur les règles de Yannick (Y2, Y3).
"""

from datetime import date
from decimal import Decimal

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps, SaisieTemps

from .forms import ProjetCreerForm, ProjetModifierForm
from .forms_taches import TacheModifierForm
from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-S5-A3"


def messages_de(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)]


class DonneesS5(TestCase):
    """Gina gère P-001 (avec des heures approuvées) et P-002 (sans heures) ; Paul est un autre gestionnaire."""

    @classmethod
    def setUpTestData(cls):
        def creer(courriel, code, prenom, nom, **autres):
            return Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom,
                                                   role=Role.objects.get(code_role=code), **autres)

        cls.gina = creer("gina@lag.example", Role.Code.GESTIONNAIRE, "Gina", "Tremblay")
        cls.paul = creer("paul@lag.example", Role.Code.GESTIONNAIRE, "Paul", "Gagnon")
        cls.ancien = creer("ancien@lag.example", Role.Code.GESTIONNAIRE, "Ancien", "Gestionnaire", is_active=False)
        cls.admin = creer("admin@lag.example", Role.Code.ADMIN, "Ada", "Admin")
        cls.marie = creer("marie@lag.example", Role.Code.DEVELOPPEUR, "Marie", "Roy")
        cls.luc = creer("luc@lag.example", Role.Code.DEVELOPPEUR, "Luc", "Côté")

        cls.projet = Projet.objects.create(
            code_projet="P-001", titre="Portail", description="Portail client", gestionnaire=cls.gina,
            heures_estimees_totales=Decimal("120"), date_debut=date(2026, 11, 2), date_echeance=date(2026, 12, 15),
        )
        cls.lot = Tache.objects.create(projet=cls.projet, nom_tache="Conception", heures_estimees=Decimal("10"))
        cls.sous = Tache.objects.create(projet=cls.projet, tache_parente=cls.lot, nom_tache="Maquettes",
                                        heures_estimees=Decimal("4"))
        Affectation.objects.create(tache=cls.lot, utilisateur=cls.marie)
        Affectation.objects.create(tache=cls.sous, utilisateur=cls.marie)   # Marie n'est comptée qu'une fois
        Affectation.objects.create(tache=cls.sous, utilisateur=cls.luc)
        # Zoé a été retirée : elle n'est plus comptée parmi les développeurs affectés.
        zoe = creer("zoe@lag.example", Role.Code.DEVELOPPEUR, "Zoé", "Lavoie")
        Affectation.objects.create(tache=cls.lot, utilisateur=zoe, est_active=False)
        # Une feuille en brouillon n'est pas une feuille approuvée.
        FeuilleTemps.objects.create(employe=cls.luc, projet=cls.projet, annee=2026, semaine_numero=48)
        feuille = FeuilleTemps.objects.create(employe=cls.marie, projet=cls.projet, annee=2026, semaine_numero=47)
        SaisieTemps.objects.create(feuille=feuille, tache=cls.sous, date_saisie=date(2026, 11, 16),
                                   heures_travaillees=Decimal("3.5"))
        FeuilleTemps.objects.filter(pk=feuille.pk).update(
            statut=FeuilleTemps.Statut.APPROUVEE, approbateur=cls.gina, date_decision=timezone.now())

        cls.vide = Projet.objects.create(code_projet="P-002", titre="Intranet", gestionnaire=cls.gina)
        cls.tache_vide = Tache.objects.create(projet=cls.vide, nom_tache="Analyse")
        Tache.objects.create(projet=cls.vide, tache_parente=cls.tache_vide, nom_tache="Entrevues")
        Affectation.objects.create(tache=cls.tache_vide, utilisateur=cls.luc)

    def donnees_projet(self, **valeurs):
        donnees = {
            "titre": "Portail client LAG", "description": "Nouvelle description", "statut": "ACTIF",
            "heures_estimees_totales": "150", "date_debut": "2026-11-02", "date_echeance": "2026-12-20",
        }
        donnees.update(valeurs)
        return donnees


# ---- Écran 42 · Modifier le projet ----


class ProjetModifierVueTests(DonneesS5):
    def setUp(self):
        self.url = reverse("projet_modifier", args=[self.projet.pk])

    def test_formulaire_et_contenu_du_projet(self):
        self.client.force_login(self.gina)
        contexte = self.client.get(self.url).context
        form = contexte["form"]
        self.assertIsInstance(form, ProjetModifierForm)
        self.assertEqual(
            list(form.fields), ["titre", "description", "statut", "heures_estimees_totales", "date_debut", "date_echeance"]
        )  # pas de code (non modifiable) ni de gestionnaire pour un gestionnaire
        self.assertEqual(form["titre"].value(), "Portail")
        self.assertEqual(
            contexte["contenu"],
            {"taches": 2, "heures_saisies": Decimal("3.5"), "developpeurs": 2, "feuilles_approuvees": 1},
        )

    def test_l_admin_voit_le_gestionnaire_responsable(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(self.url)
        champ = reponse.context["form"]["gestionnaire"]
        self.assertEqual(champ.value(), self.gina.pk)
        # Gestionnaires actifs et approuvés seulement : ni l'ancien gestionnaire inactif, ni l'admin, ni les développeurs.
        self.assertEqual(set(champ.field.queryset), {self.gina, self.paul})
        self.assertContains(reponse, 'name="gestionnaire"')

    def test_enregistrer(self):
        self.client.force_login(self.gina)
        # Un envoi truqué ne change ni le code ni le gestionnaire : ce ne sont pas des champs pour Gina.
        donnees = self.donnees_projet(statut="TERMINE", code_projet="PIRATE", gestionnaire=self.paul.pk)
        reponse = self.client.post(self.url, donnees)
        self.assertRedirects(reponse, reverse("projet_arborescence", args=[self.projet.pk]), fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Projet P-001 modifié."])
        self.projet.refresh_from_db()
        self.assertEqual(
            (self.projet.titre, self.projet.description, self.projet.statut, self.projet.heures_estimees_totales),
            ("Portail client LAG", "Nouvelle description", "TERMINE", Decimal("150")),
        )
        self.assertEqual(self.projet.date_echeance, date(2026, 12, 20))
        self.assertEqual((self.projet.code_projet, self.projet.gestionnaire), ("P-001", self.gina))

    def test_echeance_avant_le_debut(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, self.donnees_projet(titre="Autre titre", date_echeance="2026-10-01"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("date_echeance", reponse.context["form"].errors)
        self.assertEqual(reponse.context["projet"].titre, "Portail")   # l'en-tête garde le titre enregistré
        self.projet.refresh_from_db()
        self.assertEqual((self.projet.titre, self.projet.date_echeance), ("Portail", date(2026, 12, 15)))

    def test_etat_et_titre_invalides(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, self.donnees_projet(titre=" ", statut="FERME"))
        erreurs = reponse.context["form"].errors
        self.assertEqual(erreurs["titre"], ["Indiquez le titre du projet."])
        self.assertEqual(erreurs["statut"], ["Choisissez un des trois états : Actif, En attente ou Terminé."])

    def test_l_admin_transfere_le_projet(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, self.donnees_projet(gestionnaire=self.paul.pk))
        self.assertEqual(messages_de(reponse), ["Projet P-001 modifié. Gestionnaire responsable : Paul Gagnon."])
        self.projet.refresh_from_db()
        self.assertEqual(self.projet.gestionnaire, self.paul)

    def test_l_admin_ne_choisit_pas_un_gestionnaire_inactif(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, self.donnees_projet(gestionnaire=self.ancien.pk))
        self.assertEqual(reponse.context["form"].errors["gestionnaire"], ["Choisissez un gestionnaire actif et approuvé."])
        self.projet.refresh_from_db()
        self.assertEqual((self.projet.gestionnaire, self.projet.titre), (self.gina, "Portail"))

    def test_passer_a_termine_preselectionne_l_etat(self):
        self.client.force_login(self.gina)
        self.assertContains(self.client.get(f"{self.url}?etat=TERMINE"), 'value="TERMINE" checked')
        self.projet.refresh_from_db()
        self.assertEqual(self.projet.statut, Projet.Statut.ACTIF)   # rien n'est enregistré avant « Enregistrer »


# ---- Écrans 43 et 44 · Supprimer le projet ----


class ProjetSupprimerVueTests(DonneesS5):
    MOTIF = "Ce projet possède des feuilles de temps ou des heures saisies : utilisez le statut Terminé."

    def test_refusee_si_le_projet_a_des_heures(self):
        url = reverse("projet_supprimer", args=[self.projet.pk])
        self.client.force_login(self.gina)
        reponse = self.client.get(url)
        self.assertEqual(reponse.context["motif_refus"], self.MOTIF)          # écran 43
        self.assertEqual(reponse.context["contenu"]["heures_saisies"], Decimal("3.5"))
        reponse = self.client.post(url)
        self.assertTemplateUsed(reponse, "projets/projet_supprimer.html")
        self.assertContains(reponse, "utilisez le statut Terminé")
        self.assertTrue(Projet.objects.filter(pk=self.projet.pk).exists())

    def test_suppression_avec_les_taches_et_les_affectations(self):
        url = reverse("projet_supprimer", args=[self.vide.pk])
        self.client.force_login(self.gina)
        self.assertEqual(self.client.get(url).context["motif_refus"], "")    # écran 44
        reponse = self.client.post(url)
        self.assertRedirects(reponse, reverse("projets_liste"), fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Projet P-002 supprimé, avec ses tâches et ses affectations."])
        self.assertFalse(Projet.objects.filter(pk=self.vide.pk).exists())
        self.assertFalse(Tache.objects.filter(projet_id=self.vide.pk).exists())
        self.assertFalse(Affectation.objects.filter(tache_id=self.tache_vide.pk).exists())

    def test_l_admin_peut_supprimer_et_pas_un_autre_gestionnaire(self):
        url = reverse("projet_supprimer", args=[self.vide.pk])
        self.client.force_login(self.paul)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Projet.objects.filter(pk=self.vide.pk).exists())
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(url), reverse("projets_liste"), fetch_redirect_response=False)
        self.assertFalse(Projet.objects.filter(pk=self.vide.pk).exists())


# ---- Modifier une tâche ----


class TacheModifierVueTests(DonneesS5):
    def setUp(self):
        self.url = reverse("tache_modifier", args=[self.lot.pk])

    def test_formulaire_et_heures_saisies(self):
        self.client.force_login(self.gina)
        contexte = self.client.get(self.url).context
        self.assertIsInstance(contexte["form"], TacheModifierForm)
        self.assertEqual(list(contexte["form"].fields), ["nom_tache", "description", "heures_estimees", "date_echeance"])
        # Même total que la fiche de la tâche : les 3,5 h de la sous-tâche Maquettes comptent dans le lot.
        self.assertEqual(contexte["heures_saisies"], Decimal("3.5"))

    def test_enregistrer(self):
        self.client.force_login(self.gina)
        donnees = {"nom_tache": "  Conception v2 ", "description": "Écrans", "heures_estimees": "12.5",
                   "date_echeance": "2026-12-01",
                   # Ignorés : le statut et le lot parent ne se changent pas dans cet écran.
                   "statut_tache": "TERMINEE", "tache_parente": self.tache_vide.pk}
        reponse = self.client.post(self.url, donnees)
        self.assertRedirects(reponse, reverse("tache_detail", args=[self.lot.pk]), fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Tâche « Conception v2 » modifiée."])
        self.lot.refresh_from_db()
        self.assertEqual(
            (self.lot.nom_tache, self.lot.description, self.lot.heures_estimees, self.lot.date_echeance),
            ("Conception v2", "Écrans", Decimal("12.5"), date(2026, 12, 1)),
        )
        self.assertEqual((self.lot.statut_tache, self.lot.tache_parente_id), (Tache.Statut.EN_ATTENTE, None))

    def test_erreurs_du_formulaire(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, {"nom_tache": "", "heures_estimees": "-1"})
        erreurs = reponse.context["form"].errors
        self.assertEqual(erreurs["nom_tache"], ["Indiquez le nom de la tâche."])
        self.assertEqual(erreurs["heures_estimees"], ["Les heures estimées ne peuvent pas être négatives."])
        reponse = self.client.post(self.url, {"nom_tache": "Nouveau nom", "heures_estimees": ""})
        self.assertEqual(reponse.context["form"].errors["heures_estimees"], ["Indiquez les heures estimées (0 si aucune)."])
        self.assertEqual(reponse.context["tache"].nom_tache, "Conception")   # l'en-tête garde le nom enregistré
        self.lot.refresh_from_db()
        self.assertEqual((self.lot.nom_tache, self.lot.heures_estimees), ("Conception", Decimal("10")))

    def test_une_tache_de_modele_est_introuvable(self):
        modele = Projet.objects.create(code_projet="MOD-X", titre="Modèle", gestionnaire=self.gina, est_template=True)
        tache = Tache.objects.create(projet=modele, nom_tache="Étape")
        self.client.force_login(self.gina)
        self.assertEqual(self.client.get(reverse("tache_modifier", args=[tache.pk])).status_code, 404)


# ---- Modèles : enregistrer et supprimer ----


class ModelesVueTests(DonneesS5):
    def setUp(self):
        self.url = reverse("projet_modele", args=[self.projet.pk])

    def test_enregistrer_comme_modele(self):
        self.client.force_login(self.gina)
        self.assertNotIn("form", self.client.get(self.url).context)   # contrat de Julien : form après un refus
        reponse = self.client.post(self.url, {"code_projet": "MOD-PORTAIL", "titre": "Portail type"})
        modele = Projet.objects.get(code_projet="MOD-PORTAIL")
        self.assertRedirects(reponse, f"{reverse('modeles_liste')}?modele={modele.pk}", fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Modèle MOD-PORTAIL enregistré à partir de P-001 (2 tâches copiées)."])
        self.assertEqual((modele.est_template, modele.titre, modele.gestionnaire), (True, "Portail type", self.gina))
        copies = {t.nom_tache: t for t in modele.taches.all()}
        self.assertEqual(copies["Maquettes"].tache_parente, copies["Conception"])   # même arbre
        self.assertFalse(Affectation.objects.filter(tache__projet=modele).exists())
        self.assertEqual(self.projet.taches.count(), 2)                              # le projet ne change pas

    def test_code_deja_utilise_et_champs_obligatoires(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, {"code_projet": "p-001", "titre": "Copie"})   # majuscules ignorées
        self.assertTemplateUsed(reponse, "projets/projet_modele.html")
        self.assertEqual(reponse.context["form"].errors["code_projet"], ["Ce code est déjà utilisé."])
        erreurs = self.client.post(self.url, {}).context["form"].errors
        self.assertEqual(erreurs, {"code_projet": ["Indiquez le code du modèle."], "titre": ["Indiquez le nom du modèle."]})
        self.assertFalse(Projet.objects.filter(est_template=True).exists())

    def test_supprimer_un_modele(self):
        modele = Projet.objects.create(code_projet="MOD-WEB", titre="Site web", gestionnaire=self.gina, est_template=True)
        Tache.objects.create(projet=modele, tache_parente=Tache.objects.create(projet=modele, nom_tache="Lot"), nom_tache="Étape")
        url = reverse("modele_supprimer", args=[modele.pk])
        self.client.force_login(self.gina)
        reponse = self.client.post(url, {"code": "MOD-WE"})
        self.assertEqual(reponse.context["erreur_code"], "Le code saisi ne correspond pas au code du modèle.")
        self.assertTrue(Projet.objects.filter(pk=modele.pk).exists())
        reponse = self.client.post(url, {"code": "  MOD-WEB "})   # espaces autour ignorés, comme modeles.js
        self.assertRedirects(reponse, reverse("modeles_liste"), fetch_redirect_response=False)
        self.assertFalse(Projet.objects.filter(pk=modele.pk).exists())
        self.assertFalse(Tache.objects.filter(projet_id=modele.pk).exists())

    def test_l_admin_supprime_le_modele_d_un_gestionnaire(self):
        modele = Projet.objects.create(code_projet="MOD-APP", titre="Application", gestionnaire=self.paul, est_template=True)
        self.client.force_login(self.admin)
        reponse = self.client.post(reverse("modele_supprimer", args=[modele.pk]), {"code": "MOD-APP"})
        self.assertRedirects(reponse, reverse("modeles_liste"), fetch_redirect_response=False)
        self.assertFalse(Projet.objects.filter(pk=modele.pk).exists())


# ---- Écran 25 · Nouveau projet à partir d'un modèle ----


class ProjetCreerDepuisModeleTests(DonneesS5):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.modele = Projet.objects.create(code_projet="MOD-WEB", titre="Site web", description="Site vitrine",
                                           gestionnaire=cls.paul, est_template=True)
        analyse = Tache.objects.create(projet=cls.modele, nom_tache="Analyse", heures_estimees=Decimal("5"),
                                       statut_tache=Tache.Statut.ACTIVE)
        Tache.objects.create(projet=cls.modele, tache_parente=analyse, nom_tache="Entrevues", heures_estimees=Decimal("2"))
        cls.url = reverse("projet_creer")

    def donnees(self, **valeurs):
        donnees = {"code_projet": "P-010", "titre": "Site LAG", "description": "", "date_debut": "", "date_echeance": "",
                   "heures_estimees_totales": "80", "modele": self.modele.pk}
        donnees.update(valeurs)
        return donnees

    def test_liste_des_modeles_et_preselection(self):
        self.client.force_login(self.gina)
        reponse = self.client.get(f"{self.url}?modele={self.modele.pk}")
        self.assertIsInstance(reponse.context["form"], ProjetCreerForm)
        self.assertEqual(list(reponse.context["modeles"]), [self.modele])   # jamais un vrai projet
        self.assertContains(reponse, f'<option value="{self.modele.pk}" selected>')

    def test_creer_a_partir_d_un_modele(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, self.donnees())
        self.assertRedirects(reponse, reverse("tableau_de_bord"), fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Projet P-010 créé à partir du modèle MOD-WEB (2 tâches copiées)."])
        projet = Projet.objects.get(code_projet="P-010")
        self.assertEqual(
            (projet.gestionnaire, projet.statut, projet.est_template, projet.description, projet.heures_estimees_totales),
            (self.gina, Projet.Statut.ACTIF, False, "Site vitrine", Decimal("80")),   # description vide : celle du modèle
        )
        copies = {t.nom_tache: t for t in projet.taches.all()}
        self.assertEqual(copies["Entrevues"].tache_parente, copies["Analyse"])
        self.assertEqual({t.statut_tache for t in copies.values()}, {Tache.Statut.EN_ATTENTE})
        self.assertEqual(self.modele.taches.count(), 2)   # le modèle ne change pas

    def test_modele_inconnu_ou_code_deja_utilise(self):
        avant = Projet.objects.count()
        self.client.force_login(self.gina)
        # Un vrai projet n'est pas un modèle.
        reponse = self.client.post(self.url, self.donnees(modele=self.projet.pk))
        self.assertEqual(reponse.context["form"].errors["modele"], ["Ce modèle n'existe plus. Choisissez-en un autre."])
        # Le code est unique sans tenir compte des majuscules : refusé par le formulaire (MySQL compare sans
        # les majuscules) ou par la règle Y3 (SQLite des tests), le message est sous le champ dans les deux cas.
        reponse = self.client.post(self.url, self.donnees(code_projet="p-001"))
        self.assertIn("code_projet", reponse.context["form"].errors)
        # Aucun projet créé. On compte les projets : chercher « p-001 » trouverait P-001 sous MySQL.
        self.assertEqual(Projet.objects.count(), avant)

    def test_enregistrer_aussi_comme_modele(self):
        self.client.force_login(self.gina)
        reponse = self.client.post(self.url, self.donnees(modele="", enregistrer_modele="1"))
        projet = Projet.objects.get(code_projet="P-010")
        self.assertRedirects(reponse, reverse("projet_modele", args=[projet.pk]), fetch_redirect_response=False)
        self.assertEqual(messages_de(reponse), ["Projet P-010 créé.", "Choisissez maintenant le code et le nom du modèle."])
        self.assertEqual(projet.taches.count(), 0)   # sans modèle choisi, le projet commence vide


# ---- Carte A4 · Nouveau projet créé par l'administrateur (US-65, D7) ----


class ProjetCreerParAdminTests(DonneesS5):
    def setUp(self):
        self.url = reverse("projet_creer")

    def donnees(self, **valeurs):
        donnees = {"code_projet": "P-020", "titre": "Intranet RH", "description": "", "date_debut": "", "date_echeance": "",
                   "heures_estimees_totales": "60", "modele": ""}
        donnees.update(valeurs)
        return donnees

    def test_l_admin_choisit_le_gestionnaire(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(self.url)
        # Gestionnaires actifs et approuvés seulement, rien de présélectionné.
        self.assertEqual(set(reponse.context["form"]["gestionnaire"].field.queryset), {self.gina, self.paul})
        self.assertContains(reponse, '<option value="">Choisir un gestionnaire</option>')
        reponse = self.client.post(self.url, self.donnees(gestionnaire=self.paul.pk))
        self.assertRedirects(reponse, reverse("projets_liste"), fetch_redirect_response=False)   # pas de tableau de bord
        self.assertEqual(messages_de(reponse), ["Projet P-020 créé. Gestionnaire responsable : Paul Gagnon."])
        self.assertEqual(Projet.objects.get(code_projet="P-020").gestionnaire, self.paul)

    def test_l_admin_cree_depuis_un_modele(self):
        modele = Projet.objects.create(code_projet="MOD-RH", titre="RH", gestionnaire=self.gina, est_template=True)
        Tache.objects.create(projet=modele, nom_tache="Analyse")
        self.client.force_login(self.admin)
        reponse = self.client.post(self.url, self.donnees(modele=modele.pk, gestionnaire=self.paul.pk))
        self.assertEqual(
            messages_de(reponse),
            ["Projet P-020 créé à partir du modèle MOD-RH (1 tâche copiée). Gestionnaire responsable : Paul Gagnon."],
        )
        projet = Projet.objects.get(code_projet="P-020")
        self.assertEqual((projet.gestionnaire, projet.taches.count()), (self.paul, 1))

    def test_gestionnaire_obligatoire_et_actif(self):
        self.client.force_login(self.admin)
        for valeur, message in (("", "Choisissez le gestionnaire responsable."),
                                (self.ancien.pk, "Choisissez un gestionnaire actif et approuvé."),
                                (self.marie.pk, "Choisissez un gestionnaire actif et approuvé.")):
            with self.subTest(valeur=valeur):
                reponse = self.client.post(self.url, self.donnees(gestionnaire=valeur))
                self.assertEqual(reponse.context["form"].errors["gestionnaire"], [message])
        self.assertFalse(Projet.objects.filter(code_projet="P-020").exists())

    def test_un_gestionnaire_reste_responsable_de_son_projet(self):
        self.client.force_login(self.gina)
        self.assertNotIn("gestionnaire", self.client.get(self.url).context["form"].fields)
        reponse = self.client.post(self.url, self.donnees(gestionnaire=self.paul.pk))   # champ truqué : ignoré
        self.assertRedirects(reponse, reverse("tableau_de_bord"), fetch_redirect_response=False)
        self.assertEqual(Projet.objects.get(code_projet="P-020").gestionnaire, self.gina)

    def test_bouton_creer_un_projet_pour_l_admin(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("projets_liste")), f'href="{self.url}">+ Créer un projet</a>')
