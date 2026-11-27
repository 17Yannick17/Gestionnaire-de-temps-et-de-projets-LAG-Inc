"""
Écrans de gestion des comptes (carte J1 du Sprint 5), fidèles aux PNG 19 à 22 de la maquette v3 :
19 Modifier un compte, 20 Mot de passe, 21 Suppression de compte, 22 Compte avec historique,
plus le rôle et l'activation envoyés en POST depuis la liste de l'écran 12.

Les gabarits sont rendus avec le vrai contexte de la liste des comptes (vue compte_creer), complété des variables
proposées pour le contrat du Sprint 5. Les routes du Sprint 5 (carte A1) sont simulées par des vues vides,
aux adresses et sous les noms proposés : ces tests ne dépendent donc pas des vues d'Abdoul.
"""

from decimal import Decimal
from pathlib import Path

from django import forms
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import path, reverse

from config.urls import urlpatterns as routes_depot

from .models import Role, Utilisateur
from .templatetags.roles import de_nom, jours_lien_reinitialisation

MOT_DE_PASSE_TEST = "motdepasse-test-j1"


def _vide(request, pk):
    return HttpResponse()


# Routes du Sprint 5 telles que proposées pour le contrat A1 (dans comptes/urls.py : utilisateurs/<pk>/...).
# Vues simulées placées AVANT les routes du dépôt : Django prend la première adresse qui correspond,
# donc ces tests gardent leurs vues simulées même quand les vraies vues existent (carte A1).
urlpatterns = [
    path("comptes/utilisateurs/<int:pk>/modifier/", _vide, name="compte_modifier"),
    path("comptes/utilisateurs/<int:pk>/mot-de-passe/", _vide, name="compte_mot_de_passe"),
    path("comptes/utilisateurs/<int:pk>/supprimer/", _vide, name="compte_supprimer"),
    path("comptes/utilisateurs/<int:pk>/activer/", _vide, name="compte_activer"),
    path("comptes/utilisateurs/<int:pk>/role/", _vide, name="compte_role"),
] + list(routes_depot)


class FormulaireCompte(forms.ModelForm):
    """Formulaire de l'écran 19 tel que le gabarit l'attend (champs first_name, last_name, email)."""

    class Meta:
        model = Utilisateur
        fields = ["first_name", "last_name", "email"]


def compte(courriel, prenom, nom, code, actif=True):
    u = Utilisateur.objects.create_user(courriel, MOT_DE_PASSE_TEST, first_name=prenom, last_name=nom,
                                        role=Role.objects.get(code_role=code))
    u.is_active = actif
    u.statut_demande = Utilisateur.StatutDemande.APPROUVEE
    u.save()
    return u


@override_settings(ROOT_URLCONF="comptes.tests_ecrans_comptes")
class EcransComptesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = compte("oussama.jebbar@lag.example", "Oussama", "Jebbar", Role.Code.ADMIN)
        cls.mickael = compte("mickael.brassard@lag.example", "Mickael", "Brassard", Role.Code.GESTIONNAIRE)
        cls.julien = compte("julien.zongo@lag.example", "Julien", "Zongo", Role.Code.DEVELOPPEUR)
        cls.yannick = compte("yannick.hien@lag.example", "Yannick", "Hien", Role.Code.DEVELOPPEUR)
        cls.arda = compte("arda.guler@lag.example", "Arda", "Guler", Role.Code.DEVELOPPEUR)
        cls.mark = compte("mark.carney@lag.example", "Mark", "Carney", Role.Code.DEVELOPPEUR, actif=False)

    def setUp(self):
        self.client.force_login(self.admin)

    def ecran(self, gabarit, **variables):
        """Rend un écran 19 à 22 par-dessus la vraie liste des comptes, comme le fera la vue."""
        contexte = self.client.get(reverse("compte_creer")).context[0].flatten()
        contexte.update(variables)
        requete = RequestFactory().get("/")
        requete.user = self.admin
        return render_to_string(gabarit, contexte, request=requete)

    # ----- Écran 19 · Modifier un compte -----

    def test_19_fenetre_preremplie_par_dessus_la_liste(self):
        html = self.ecran("comptes/compte_modifier.html", cible=self.yannick, form=FormulaireCompte(instance=self.yannick))
        self.assertIn('id="titre-modale">Modifier le compte</h2>', html)
        self.assertIn("Développeur · le rôle se change directement dans la liste", html)
        self.assertIn(">YH</span>", html)
        self.assertIn('value="Yannick"', html)
        self.assertIn('value="Hien"', html)
        self.assertIn('value="yannick.hien@lag.example"', html)
        self.assertIn(">Prénom *</label>", html)
        self.assertIn(">Nom *</label>", html)
        self.assertIn(">Courriel de connexion *</label>", html)
        self.assertIn("Le nouveau courriel servira à la prochaine connexion.", html)
        self.assertIn('<button class="lag-bouton-orange" type="submit">Enregistrer</button>', html)
        self.assertIn(f'href="{reverse("compte_creer")}" data-fermer-modale>Annuler</a>', html)
        # Fenêtre ouverte par le serveur, sur la liste de l'écran 12 (fond assombri)
        self.assertIn("lag-cpt-dialogue--large", html)
        self.assertIn('open aria-modal="true"', html)
        self.assertIn("data-fond-modale", html)
        self.assertIn("Mickael Brassard", html)
        self.assertIn("<title>Modifier le compte · Utilisateurs · LAG Inc.</title>", html)

    def test_19_erreurs_sous_les_champs(self):
        form = FormulaireCompte({"first_name": "", "last_name": "Hien", "email": "pas-un-courriel"}, instance=self.yannick)
        self.assertFalse(form.is_valid())
        html = self.ecran("comptes/compte_modifier.html", cible=self.yannick, form=form)
        self.assertEqual(html.count("lag-champ lag-champ--erreur"), 2)
        self.assertIn('aria-describedby="erreur-prenom"', html)
        self.assertIn('id="erreur-courriel" role="alert"', html)
        self.assertIn('aria-describedby="erreur-courriel aide-courriel"', html)

    # ----- Écran 20 · Mot de passe -----

    def test_20_confirmation_sans_aucun_mot_de_passe(self):
        html = self.ecran("comptes/compte_mot_de_passe.html", cible=self.julien)
        self.assertIn("Réinitialiser le mot de passe de Julien Zongo ?", html)
        self.assertIn("julien.zongo@lag.example · Développeur", html)
        # Décision D2 : pas de courriel, le lien est créé puis transmis par l'administrateur.
        self.assertIn("Un lien de réinitialisation est créé pour <strong>julien.zongo@lag.example</strong>. "
                      "Vous le transmettez à la personne, qui y choisit elle-même son nouveau mot de passe.", html)
        self.assertNotIn("envoyé à", html)
        self.assertIn("L'ancien mot de passe cesse de fonctionner immédiatement.", html)
        self.assertIn("seul leur hachage est enregistré.", html)
        self.assertEqual(html.count('class="lag-cpt-etapes__numero"'), 3)
        self.assertIn(">Réinitialiser et afficher le lien</button>", html)
        self.assertNotIn("data-lien-a-copier", html)
        # Ni le mot de passe ni son hachage ne sont envoyés au navigateur (US-57).
        self.assertNotIn(MOT_DE_PASSE_TEST, html)
        self.assertNotIn(self.julien.password, html)
        self.assertNotIn("pbkdf2", html)

    def test_20_lien_affiche_apres_l_envoi(self):
        lien = "http://testserver/comptes/reinitialiser/Mw/cb1z9x-0123456789abcdef/"
        html = self.ecran("comptes/compte_mot_de_passe.html", cible=self.julien, lien_reinitialisation=lien)
        self.assertIn('id="titre-modale">Lien de réinitialisation créé</h2>', html)
        self.assertIn("julien.zongo@lag.example · Développeur", html)
        self.assertIn('for="lien-reinitialisation">Lien à transmettre à Julien Zongo</label>', html)
        self.assertIn(f'value="{lien}" readonly aria-describedby="aide-lien" data-lien-a-copier>', html)
        # « Copier » n'apparaît qu'avec JavaScript ; l'état de la copie est annoncé aux lecteurs d'écran.
        self.assertIn('type="button" data-copier-lien hidden>Copier</button>', html)
        self.assertIn('role="status" data-etat-copie>', html)
        self.assertIn("Il ne sert qu'une seule fois et expire dans 3 jours.", html)
        self.assertIn("L'ancien mot de passe ne fonctionne déjà plus.", html)
        self.assertIn("(8 caractères au moins)", html)
        self.assertIn(f'<a class="lag-bouton-orange" href="{reverse("compte_creer")}" data-fermer-modale>Terminer</a>', html)
        # Plus de formulaire : un second envoi créerait un autre lien.
        self.assertNotIn('<form method="post">', html.split('id="titre-modale"')[1])
        self.assertNotIn("Réinitialiser et afficher le lien", html)
        self.assertNotIn(MOT_DE_PASSE_TEST, html)
        self.assertNotIn(self.julien.password, html)

    @override_settings(PASSWORD_RESET_TIMEOUT=60 * 60 * 24)
    def test_20_duree_du_lien_au_singulier(self):
        html = self.ecran("comptes/compte_mot_de_passe.html", cible=self.arda, lien_reinitialisation="http://testserver/x/")
        self.assertIn("expire dans 1 jour.", html)
        self.assertIn("Lien à transmettre à Arda Guler", html)

    # ----- Écran 21 · Suppression de compte -----

    def test_21_compte_sans_donnee_liee(self):
        liens = {"heures_saisies": Decimal("0"), "taches_affectees": 0, "projets_geres": 0, "feuilles_approuvees": 0}
        html = self.ecran("comptes/compte_supprimer.html", cible=self.arda, liens=liens, motif_refus="", peut_desactiver=False)
        self.assertIn("Supprimer le compte d&#x27;Arda Guler ?", html)
        self.assertIn("arda.guler@lag.example · Développeur", html)
        self.assertIn("<dt>Heures saisies</dt><dd>Aucune</dd>", html)
        self.assertIn("<dt>Tâches affectées</dt><dd>Aucune</dd>", html)
        self.assertIn("<dt>Projets gérés</dt><dd>Aucun</dd>", html)
        self.assertIn("<dt>Feuilles approuvées</dt><dd>Aucune</dd>", html)
        self.assertIn("Ce compte n'a aucune donnée liée. La suppression est définitive", html)
        self.assertIn(f'action="{reverse("compte_supprimer", args=[self.arda.pk])}"', html)
        self.assertIn('<button class="lag-bouton-rouge" type="submit">Supprimer le compte</button>', html)
        self.assertNotIn("Suppression impossible.", html)

    # ----- Écran 22 · Compte avec historique -----

    def test_22_suppression_refusee_et_desactivation_proposee(self):
        liens = {"heures_saisies": Decimal("78.50"), "taches_affectees": 4, "projets_geres": 0, "feuilles_approuvees": 1}
        motif = ("L'historique de ce compte (heures saisies et feuilles approuvées) doit être conservé. "
                 "Désactivez-le plutôt : il ne pourra plus se connecter et ses heures restent intactes.")
        html = self.ecran("comptes/compte_supprimer.html", cible=self.julien, liens=liens, motif_refus=motif,
                          peut_desactiver=True)
        self.assertIn("Supprimer le compte de Julien Zongo ?", html)
        self.assertIn("<dt>Heures saisies</dt><dd>78,5 h</dd>", html)
        self.assertIn("<dt>Tâches affectées</dt><dd>4</dd>", html)
        self.assertIn("<dt>Projets gérés</dt><dd>Aucun</dd>", html)
        self.assertIn("<dt>Feuilles approuvées</dt><dd>1</dd>", html)
        self.assertIn('role="alert"', html)
        self.assertIn("<strong>Suppression impossible.</strong> L&#x27;historique de ce compte", html)
        self.assertIn("data-fermer-modale>Fermer</a>", html)
        self.assertIn(f'action="{reverse("compte_activer", args=[self.julien.pk])}"', html)
        self.assertIn(">Désactiver le compte</button>", html)
        self.assertNotIn(">Supprimer le compte</button>", html)

    def test_22_sans_desactivation_pour_un_gestionnaire_de_projets(self):
        liens = {"heures_saisies": None, "taches_affectees": 0, "projets_geres": 2, "feuilles_approuvees": 0}
        html = self.ecran("comptes/compte_supprimer.html", cible=self.mickael, liens=liens,
                          motif_refus="Ce compte est gestionnaire de 2 projets.", peut_desactiver=False)
        self.assertIn("<dt>Projets gérés</dt><dd>2</dd>", html)
        self.assertIn("<dt>Heures saisies</dt><dd>Aucune</dd>", html)
        self.assertIn("Suppression impossible.", html)
        self.assertNotIn("Désactiver le compte</button>", html)

    # ----- Écran 12 · rôle et activation -----

    def test_12_role_et_activation_en_post(self):
        html = self.client.get(reverse("compte_creer")).content.decode()
        self.assertIn(f'action="{reverse("compte_role", args=[self.julien.pk])}" data-role-auto', html)
        self.assertIn('<select class="lag-adm-comptes__role" name="role" aria-label="Rôle de Julien Zongo">', html)
        self.assertIn('type="submit" data-sans-js>Changer</button>', html)
        self.assertIn(f'method="post" action="{reverse("compte_activer", args=[self.julien.pk])}"', html)
        self.assertIn('aria-label="Désactiver le compte de Julien Zongo">Désactiver</button>', html)
        self.assertIn('aria-label="Activer le compte de Mark Carney">Activer</button>', html)
        self.assertIn(f'href="{reverse("compte_modifier", args=[self.julien.pk])}">Modifier</a>', html)
        self.assertIn(f'href="{reverse("compte_supprimer", args=[self.julien.pk])}">Supprimer</a>', html)
        self.assertNotIn('title="Écran à venir"', html)
        self.assertIn("js/comptes.js", html)
        self.assertIn("css/comptes.css", html)

    def test_12_sans_fenetre_ouverte(self):
        html = self.client.get(reverse("compte_creer")).content.decode()
        self.assertNotIn("data-modale-serveur", html)
        self.assertNotIn("data-fond-modale", html)


class OutilsComptesTests(TestCase):
    def test_jours_lien_reinitialisation(self):
        self.assertEqual(jours_lien_reinitialisation(), 3)  # réglage par défaut de Django
        with self.settings(PASSWORD_RESET_TIMEOUT=3600):
            self.assertEqual(jours_lien_reinitialisation(), 1)

    def test_de_nom_elide_devant_une_voyelle(self):
        self.assertEqual(de_nom("Arda Guler"), "d'Arda Guler")
        self.assertEqual(de_nom("Oussama Jebbar"), "d'Oussama Jebbar")
        self.assertEqual(de_nom("Julien Zongo"), "de Julien Zongo")
        self.assertEqual(de_nom("Yannick Hien"), "de Yannick Hien")

    def test_aucun_tiret_long_ni_moyen_dans_les_fichiers_de_la_carte(self):
        racine = Path(settings.BASE_DIR)
        fichiers = [
            "templates/comptes/compte_creer.html", "templates/comptes/modale_compte.html",
            "templates/comptes/compte_modifier.html", "templates/comptes/compte_mot_de_passe.html",
            "templates/comptes/compte_supprimer.html", "templates/comptes/partials/carte_compte.html",
            "static/css/comptes.css", "static/js/comptes.js", "comptes/templatetags/roles.py",
            "comptes/tests_ecrans_comptes.py",
        ]
        for nom in fichiers:
            texte = (racine / nom).read_text(encoding="utf-8")
            self.assertNotIn(chr(0x2014), texte, nom)  # tiret long
            self.assertNotIn(chr(0x2013), texte, nom)  # tiret moyen
