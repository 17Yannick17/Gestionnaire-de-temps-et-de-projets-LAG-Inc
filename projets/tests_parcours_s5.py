"""
Carte A4 (Sprint 5) : parcours complet des trois rôles, de l'inscription à l'approbation des heures,
avec toutes les vues réelles (aucune vue simulée). Il vérifie que les cartes Y, A et J fonctionnent ensemble.

Le parcours suit l'ordre d'une démonstration : un visiteur s'inscrit, l'administrateur valide les comptes et les gère,
le gestionnaire crée et suit son projet, le développeur saisit et soumet ses heures, le gestionnaire les refuse
puis les approuve, l'administrateur termine par les règles de conservation (désactiver plutôt que supprimer).
"""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.messages import get_messages
from django.test import Client, TestCase
from django.urls import reverse

from comptes.models import Role, Utilisateur
from temps.models import FeuilleTemps

from .models import Affectation, Projet, Tache

MOT_DE_PASSE = "Lag-Parcours-2026!"
NOUVEAU_MOT_DE_PASSE = "Lag-Nouveau-2026!"


def messages_de(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)]


class ParcoursTroisRolesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Utilisateur.objects.create_user(
            "admin@lag.example", MOT_DE_PASSE, first_name="Ada", last_name="Admin",
            role=Role.objects.get(code_role=Role.Code.ADMIN),
        )

    # ---- Outils ----

    def connecter(self, courriel, mot_de_passe=MOT_DE_PASSE):
        """Connexion par le vrai formulaire : renvoie un navigateur connecté et la page d'arrivée."""
        navigateur = Client()
        reponse = navigateur.post(reverse("connexion"), {"username": courriel, "password": mot_de_passe}, follow=True)
        return navigateur, reponse

    def inscrire(self, prenom, nom, courriel):
        reponse = Client().post(reverse("inscription"), {
            "first_name": prenom, "last_name": nom, "email": courriel,
            "password1": MOT_DE_PASSE, "password2": MOT_DE_PASSE,
        })
        self.assertTemplateUsed(reponse, "registration/inscription_reussie.html")
        return Utilisateur.objects.get(email=courriel)

    # ---- Le parcours ----

    def test_parcours_complet(self):
        lundi = date.today() - timedelta(days=date.today().weekday())
        annee, semaine, _ = lundi.isocalendar()

        # 1. Visiteur : trois demandes de compte. Tant qu'elles ne sont pas validées, la connexion est refusée.
        gina = self.inscrire("Gina", "Tremblay", "gina@lag.example")
        marie = self.inscrire("Marie", "Roi", "marie@lag.example")
        paul = self.inscrire("Paul", "Gagnon", "paul@lag.example")
        _, arrivee = self.connecter("gina@lag.example")
        self.assertFalse(arrivee.context["user"].is_authenticated)

        # 2. Administrateur : il valide les demandes avec le bon rôle (US-63), puis corrige un nom (US-54).
        admin, arrivee = self.connecter("admin@lag.example")
        self.assertTemplateUsed(arrivee, "comptes/compte_creer.html")   # espace de l'administrateur
        self.assertContains(admin.get(f"{reverse('compte_creer')}?onglet=demandes"), "gina@lag.example")
        for compte, role in ((gina, "GESTIONNAIRE"), (marie, "DEVELOPPEUR"), (paul, "GESTIONNAIRE")):
            admin.post(reverse("demande_approuver", args=[compte.pk]), {"role": role})
        reponse = admin.post(reverse("compte_modifier", args=[marie.pk]),
                             {"first_name": "Marie", "last_name": "Roy", "email": "marie@lag.example"})
        self.assertRedirects(reponse, reverse("compte_creer"), fetch_redirect_response=False)

        # Mot de passe oublié (US-57, D2) : l'administrateur obtient un lien, Marie choisit son mot de passe.
        lien = admin.post(reverse("compte_mot_de_passe", args=[marie.pk])).context["lien_reinitialisation"]
        visiteur = Client()
        formulaire = visiteur.get(lien, follow=True)
        self.assertTemplateUsed(formulaire, "registration/password_reset_confirm.html")
        reponse = visiteur.post(formulaire.redirect_chain[-1][0],
                                {"new_password1": NOUVEAU_MOT_DE_PASSE, "new_password2": NOUVEAU_MOT_DE_PASSE})
        self.assertRedirects(reponse, reverse("password_reset_complete"), fetch_redirect_response=False)

        # 3. Gestionnaire : projet, tâches, équipe, suivi (US-01, 08, 10, 11, 14, 15, 17, 25).
        gestion, arrivee = self.connecter("gina@lag.example")
        self.assertTemplateUsed(arrivee, "projets/tableau_de_bord.html")
        gestion.post(reverse("projet_creer"), {
            "code_projet": "P-100", "titre": "Portail client", "description": "", "date_debut": "",
            "date_echeance": "", "heures_estimees_totales": "120", "modele": "",
        })
        projet = Projet.objects.get(code_projet="P-100")
        gestion.post(reverse("tache_creer", args=[projet.pk]), {
            "nom_tache": "Analyse", "description": "", "heures_estimees": "10", "date_echeance": "",
            "statut_tache": "EN_ATTENTE", "developpeurs": [marie.pk],
        })
        lot = Tache.objects.get(projet=projet, nom_tache="Analyse")
        gestion.post(f"{reverse('tache_creer', args=[projet.pk])}?parent={lot.pk}", {
            "nom_tache": "Entrevues", "description": "", "heures_estimees": "4", "date_echeance": "",
            "statut_tache": "EN_ATTENTE",
        })
        sous = Tache.objects.get(projet=projet, nom_tache="Entrevues")
        self.assertEqual(sous.tache_parente, lot)
        self.assertTrue(Affectation.objects.filter(tache=lot, utilisateur=marie, est_active=True).exists())
        gestion.post(reverse("tache_statut", args=[lot.pk]), {"statut": "ACTIVE"})
        for nom in ("projet_arborescence", "projet_kanban"):
            self.assertEqual(gestion.get(reverse(nom, args=[projet.pk])).status_code, 200)

        # Sprint 5 : modifier la tâche et le projet (US-13, US-05, US-06), modèle et projet depuis le modèle (US-19 à 23).
        gestion.post(reverse("tache_modifier", args=[lot.pk]),
                     {"nom_tache": "Analyse des besoins", "description": "", "heures_estimees": "12", "date_echeance": ""})
        gestion.post(reverse("projet_modifier", args=[projet.pk]), {
            "titre": "Portail client LAG", "description": "", "statut": "ACTIF",
            "heures_estimees_totales": "150", "date_debut": "", "date_echeance": "",
        })
        gestion.post(reverse("projet_modele", args=[projet.pk]), {"code_projet": "MOD-PORTAIL", "titre": "Portail type"})
        modele = Projet.objects.get(code_projet="MOD-PORTAIL", est_template=True)
        self.assertContains(gestion.get(reverse("modeles_liste")), "MOD-PORTAIL")
        gestion.post(reverse("projet_creer"), {
            "code_projet": "P-101", "titre": "Portail fournisseurs", "description": "", "date_debut": "",
            "date_echeance": "", "heures_estimees_totales": "90", "modele": modele.pk,
        })
        copie = Projet.objects.get(code_projet="P-101")
        self.assertEqual(copie.taches.count(), 2)
        lot.refresh_from_db()
        projet.refresh_from_db()
        self.assertEqual((lot.nom_tache, projet.titre), ("Analyse des besoins", "Portail client LAG"))

        # 4. Développeur : Mes tâches, heures de la semaine, soumission (US-30, 32, 35, 38, 68).
        dev, arrivee = self.connecter("marie@lag.example", NOUVEAU_MOT_DE_PASSE)
        self.assertTemplateUsed(arrivee, "projets/taches_liste.html")
        self.assertContains(arrivee, "Analyse des besoins")
        url_semaine = reverse("feuille_semaine", args=[annee, semaine])
        champ = f"{lot.pk}-{lundi.isoformat()}"
        dev.post(url_semaine, {f"h-{champ}": "3.5", f"n-{champ}": "Entrevue avec le client"})
        dev.post(reverse("feuille_soumettre", args=[annee, semaine]))
        feuille = FeuilleTemps.objects.get(employe=marie, projet=projet, annee=annee, semaine_numero=semaine)
        self.assertEqual(feuille.statut, FeuilleTemps.Statut.SOUMISE)

        # 5. Gestionnaire : refus avec motif, correction par le développeur, puis approbation (US-41, 43, 44).
        self.assertEqual(gestion.get(reverse("feuille_detail", args=[feuille.pk])).status_code, 200)
        gestion.post(reverse("feuille_refuser", args=[feuille.pk]), {"motif": "Précisez la note."})
        self.assertContains(dev.get(url_semaine), "Précisez la note.")
        dev.post(url_semaine, {f"h-{champ}": "4", f"n-{champ}": "Entrevue et compte rendu"})
        dev.post(reverse("feuille_soumettre", args=[annee, semaine]))
        gestion.post(reverse("feuille_approuver", args=[feuille.pk]))
        feuille.refresh_from_db()
        self.assertEqual((feuille.statut, feuille.approbateur), (FeuilleTemps.Statut.APPROUVEE, gina))
        self.assertEqual(feuille.saisies.get().heures_travaillees, Decimal("4"))

        # Supprimer un projet (US-07, D10) : refusé avec des heures, permis sans.
        self.assertEqual(gestion.post(reverse("projet_supprimer", args=[projet.pk])).status_code, 200)
        gestion.post(reverse("projet_supprimer", args=[copie.pk]))
        self.assertEqual(set(Projet.objects.filter(est_template=False).values_list("code_projet", flat=True)), {"P-100"})

        # 6. Administrateur : règles de conservation et projets de tous (US-55, 56, 58, 64, 65).
        reponse = admin.get(reverse("compte_supprimer", args=[marie.pk]))
        self.assertEqual(reponse.context["motif_refus"], "Ce compte a des données : désactivez-le plutôt.")
        admin.post(reverse("compte_activer", args=[marie.pk]))                       # désactivée
        _, arrivee = self.connecter("marie@lag.example", NOUVEAU_MOT_DE_PASSE)
        self.assertFalse(arrivee.context["user"].is_authenticated)
        admin.post(reverse("compte_activer", args=[marie.pk]))                       # réactivée
        # Gina gère P-100 : son rôle ne change pas tant que l'administrateur n'a pas transféré le projet.
        reponse = admin.post(reverse("compte_role", args=[gina.pk]), {"role": "DEVELOPPEUR"})
        self.assertEqual(messages_de(reponse)[-1], "Transférez d'abord les projets gérés par ce compte.")
        admin.post(reverse("projet_modifier", args=[projet.pk]), {
            "titre": projet.titre, "description": "", "statut": "TERMINE", "heures_estimees_totales": "150",
            "date_debut": "", "date_echeance": "", "gestionnaire": paul.pk,
        })
        projet.refresh_from_db()
        self.assertEqual((projet.gestionnaire, projet.statut), (paul, Projet.Statut.TERMINE))
        # Il reste à Gina le modèle MOD-PORTAIL : il ne bloque plus son changement de rôle (carte A4)...
        reponse = admin.post(reverse("compte_role", args=[gina.pk]), {"role": "DEVELOPPEUR"})
        self.assertEqual(messages_de(reponse)[-1], "Rôle de Gina Tremblay : Développeur.")
        # ... mais il bloque toujours la suppression de son compte : on la désactive plutôt (D5).
        fenetre = admin.get(reverse("compte_supprimer", args=[gina.pk])).context
        self.assertEqual((fenetre["motif_refus"], fenetre["peut_desactiver"]),
                         ("Ce compte a des données : désactivez-le plutôt.", True))
        # L'administrateur crée aussi un projet et choisit son gestionnaire (US-65, D7).
        reponse = admin.post(reverse("projet_creer"), {
            "code_projet": "P-200", "titre": "Intranet", "description": "", "date_debut": "", "date_echeance": "",
            "heures_estimees_totales": "40", "modele": "", "gestionnaire": paul.pk,
        })
        self.assertRedirects(reponse, reverse("projets_liste"), fetch_redirect_response=False)
        self.assertEqual(Projet.objects.get(code_projet="P-200").gestionnaire, paul)
        # Un compte sans données se supprime (US-58).
        visiteur_inscrit = self.inscrire("Léo", "Essai", "leo@lag.example")
        admin.post(reverse("demande_approuver", args=[visiteur_inscrit.pk]), {"role": "DEVELOPPEUR"})
        admin.post(reverse("compte_supprimer", args=[visiteur_inscrit.pk]))
        self.assertFalse(Utilisateur.objects.filter(email="leo@lag.example").exists())
