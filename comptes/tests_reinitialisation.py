"""
Écrans 45 et 46 (décision D2 du Sprint 5) : la personne ouvre le lien transmis par l'administrateur (écran 20),
choisit son nouveau mot de passe, puis voit la confirmation.

Les routes d'Abdoul n'existent pas encore : elles sont simulées avec les vues de Django
(PasswordResetConfirmView et PasswordResetCompleteView), aux adresses proposées. Les vues cherchent d'elles-mêmes
registration/password_reset_confirm.html et registration/password_reset_complete.html : ces tests vérifient que ce
sont bien les gabarits LAG (et non ceux de l'administration de Django) et que tout le parcours fonctionne.
"""

from pathlib import Path

from django.conf import settings
from django.contrib.auth import views as auth_views
from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase, override_settings
from django.urls import path, reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from config.urls import urlpatterns as routes_depot

from .models import Role, Utilisateur

MOT_DE_PASSE_TEST = "motdepasse-test-d2"
NOUVEAU = "lagon-tropical-2026"

urlpatterns = list(routes_depot) + [
    path("comptes/reinitialiser/<uidb64>/<token>/",
         auth_views.PasswordResetConfirmView.as_view(success_url=reverse_lazy("password_reset_complete")),
         name="password_reset_confirm"),
    path("comptes/reinitialiser/termine/", auth_views.PasswordResetCompleteView.as_view(),
         name="password_reset_complete"),
]


@override_settings(ROOT_URLCONF="comptes.tests_reinitialisation")
class ReinitialisationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.julien = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR))
        cls.julien.statut_demande = Utilisateur.StatutDemande.APPROUVEE
        cls.julien.save()

    def lien(self):
        """Ce que fera la vue de l'écran 20 : mot de passe inutilisable d'abord, puis le jeton."""
        self.julien.set_unusable_password()
        self.julien.save()
        uid = urlsafe_base64_encode(force_bytes(self.julien.pk))
        return reverse("password_reset_confirm", args=[uid, default_token_generator.make_token(self.julien)])

    def ouvrir(self):
        """Django remplace le jeton de l'adresse par « set-password » (gardé en session), puis affiche la page."""
        reponse = self.client.get(self.lien())
        self.assertEqual(reponse.status_code, 302)
        return reponse.url, self.client.get(reponse.url).content.decode()

    def test_45_formulaire_lag(self):
        _, html = self.ouvrir()
        self.assertIn("<title>Nouveau mot de passe · LAG Inc.</title>", html)
        self.assertIn('class="connexion__carte"', html)
        self.assertIn('id="nouveau-titre">Choisissez votre mot de passe</h1>', html)
        self.assertIn("Pour le compte <strong>julien.zongo@lag.example</strong>.", html)
        self.assertIn("votre ancien mot de passe ne fonctionne déjà plus.", html)
        self.assertIn('name="new_password1"', html)
        self.assertIn('name="new_password2"', html)
        self.assertEqual(html.count('autocomplete="new-password"'), 2)
        self.assertIn('data-critere="longueur">8 caractères ou plus', html)
        self.assertIn('data-afficher-mdp hidden>Afficher</button>', html)
        self.assertIn(">Enregistrer le mot de passe</button>", html)
        self.assertIn("js/connexion.js", html)
        self.assertNotIn("Django", html)  # pas le gabarit de l'administration

    def test_45_erreurs(self):
        adresse, _ = self.ouvrir()
        html = self.client.post(adresse, {"new_password1": "1234", "new_password2": "5678"}).content.decode()
        self.assertIn("champ", html)
        self.assertIn("à corriger", html)
        self.assertIn('href="#id_new_password2">Confirmer le mot de passe :', html)
        self.assertIn('id="erreur-password2"', html)
        self.assertIn('aria-invalid="true" aria-describedby="erreur-password2"', html)
        self.assertNotIn('value="1234"', html)

    def test_parcours_complet_puis_lien_use(self):
        adresse, _ = self.ouvrir()
        reponse = self.client.post(adresse, {"new_password1": NOUVEAU, "new_password2": NOUVEAU})
        self.assertRedirects(reponse, reverse("password_reset_complete"))
        html = self.client.get(reverse("password_reset_complete")).content.decode()
        self.assertIn("<title>Mot de passe enregistré · LAG Inc.</title>", html)
        self.assertIn('id="reussite-titre">Mot de passe enregistré</h1>', html)
        self.assertIn(f'href="{reverse("connexion")}">Se connecter</a>', html)
        self.julien.refresh_from_db()
        self.assertTrue(self.julien.check_password(NOUVEAU))
        # Le même lien ne sert plus : écran 45, variante « lien non valable »
        self.client.logout()
        uid = urlsafe_base64_encode(force_bytes(self.julien.pk))
        html = self.client.get(reverse("password_reset_confirm", args=[uid, "cb1z9x-faux"])).content.decode()
        self.assertIn("<title>Lien non valable · LAG Inc.</title>", html)
        self.assertIn("Ce lien n'est plus valable", html)
        self.assertIn("<strong>Il a déjà servi ou il a expiré.</strong>", html)
        self.assertIn(f'href="{reverse("connexion")}">Revenir à la connexion</a>', html)
        self.assertNotIn('name="new_password1"', html)

    def test_jeton_cree_avant_le_changement_refuse(self):
        """Rappel pour la vue de l'écran 20 : un jeton créé AVANT set_unusable_password ne sert à rien."""
        uid = urlsafe_base64_encode(force_bytes(self.julien.pk))
        jeton = default_token_generator.make_token(self.julien)
        self.julien.set_unusable_password()
        self.julien.save()
        html = self.client.get(reverse("password_reset_confirm", args=[uid, jeton]), follow=True).content.decode()
        self.assertIn("Ce lien n'est plus valable", html)

    def test_aucun_tiret_long_ni_moyen(self):
        racine = Path(settings.BASE_DIR)
        for nom in ["templates/registration/password_reset_confirm.html",
                    "templates/registration/password_reset_complete.html", "comptes/tests_reinitialisation.py"]:
            texte = (racine / nom).read_text(encoding="utf-8")
            self.assertNotIn(chr(0x2014), texte, nom)
            self.assertNotIn(chr(0x2013), texte, nom)
