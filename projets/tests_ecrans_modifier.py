"""
Écrans de la carte J2 du Sprint 5, fidèles aux PNG de la maquette v3 :
42 Modifier le projet, 43 Suppression refusée, 44 Suppression de projet, et Modifier une tâche (sans PNG : mise en page
de l'écran 27).

Les routes du Sprint 5 (carte A1) sont simulées aux adresses et sous les noms proposés : ces vues de test rendent les
vrais gabarits avec les variables proposées pour le contrat (projet, form, contenu, motif_refus ; tache, heures_saisies).
Ainsi l'en-tête, l'onglet actif et les liens sont vérifiés sans dépendre des vues d'Abdoul (carte A3).
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

from django import forms
from django.conf import settings
from django.shortcuts import get_object_or_404, render
from django.test import TestCase, override_settings
from django.urls import path, reverse

from comptes.models import Role, Utilisateur
from config.urls import urlpatterns as routes_depot

from .models import Affectation, Projet, Tache

MOT_DE_PASSE_TEST = "motdepasse-test-j2"
CONTENU = {}  # contenu du projet de la vue simulée, fixé par chaque test


class FormulaireProjet(forms.ModelForm):
    class Meta:
        model = Projet
        fields = ["titre", "description", "statut", "heures_estimees_totales", "date_debut", "date_echeance"]


class FormulaireProjetAdmin(FormulaireProjet):
    """Décision D9 : pour l'administrateur seulement, le formulaire ajoute le gestionnaire responsable."""

    class Meta(FormulaireProjet.Meta):
        fields = FormulaireProjet.Meta.fields + ["gestionnaire"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["gestionnaire"].queryset = Utilisateur.objects.filter(
            role__code_role=Role.Code.GESTIONNAIRE, is_active=True).order_by("first_name")


class FormulaireTache(forms.ModelForm):
    class Meta:
        model = Tache
        fields = ["nom_tache", "description", "heures_estimees", "date_echeance"]


def _projet_modifier(request, projet_id):
    projet = get_object_or_404(Projet, pk=projet_id)
    classe = FormulaireProjetAdmin if CONTENU.get("admin") else FormulaireProjet
    form = classe(request.POST or None, instance=projet)
    if request.method == "POST":
        form.is_valid()
    return render(request, "projets/projet_modifier.html", {"projet": projet, "form": form, "contenu": CONTENU})


def _projet_supprimer(request, projet_id):
    projet = get_object_or_404(Projet, pk=projet_id)
    return render(request, "projets/projet_supprimer.html", {
        "projet": projet, "form": FormulaireProjet(instance=projet), "contenu": CONTENU,
        "motif_refus": CONTENU.get("motif_refus", ""),
    })


def _tache_modifier(request, tache_id):
    tache = get_object_or_404(Tache, pk=tache_id)
    return render(request, "projets/tache_modifier.html", {
        "projet": tache.projet, "tache": tache, "form": FormulaireTache(instance=tache), "heures_saisies": Decimal("12.5"),
    })


# Routes du Sprint 5 telles que proposées pour le contrat A1 (dans projets/urls.py, donc sous /projets/).
# Vues simulées placées AVANT les routes du dépôt : Django prend la première adresse qui correspond,
# donc ces tests gardent leurs vues simulées même quand les vraies vues existent (carte A1).
urlpatterns = [
    path("projets/<int:projet_id>/modifier/", _projet_modifier, name="projet_modifier"),
    path("projets/<int:projet_id>/supprimer/", _projet_supprimer, name="projet_supprimer"),
    path("projets/taches/<int:tache_id>/modifier/", _tache_modifier, name="tache_modifier"),
] + list(routes_depot)


@override_settings(ROOT_URLCONF="projets.tests_ecrans_modifier")
class EcransModifierTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mickael = Utilisateur.objects.create_user(
            "mickael.brassard@lag.example", MOT_DE_PASSE_TEST, first_name="Mickael", last_name="Brassard",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE))
        cls.julien = Utilisateur.objects.create_user(
            "julien.zongo@lag.example", MOT_DE_PASSE_TEST, first_name="Julien", last_name="Zongo",
            role=Role.objects.get(code_role=Role.Code.DEVELOPPEUR))
        cls.projet = Projet.objects.create(
            code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.mickael,
            description="Portail web permettant aux clients de LAG Inc. de suivre leurs demandes et leurs factures.",
            heures_estimees_totales=Decimal("240.00"), date_debut=date(2026, 9, 7), date_echeance=date(2026, 12, 18))
        cls.vide = Projet.objects.create(
            code_projet="PRJ-2026-022", titre="Plateforme de formation interne", gestionnaire=cls.mickael,
            heures_estimees_totales=200, statut=Projet.Statut.EN_ATTENTE)
        cls.lot = Tache.objects.create(projet=cls.projet, nom_tache="Développement", heures_estimees=80)
        cls.tache = Tache.objects.create(projet=cls.projet, tache_parente=cls.lot, nom_tache="Gestion des rôles",
                                         heures_estimees=Decimal("28.00"), statut_tache="ACTIVE")
        Affectation.objects.create(tache=cls.tache, utilisateur=cls.julien)

    def setUp(self):
        self.client.force_login(self.mickael)
        CONTENU.clear()

    def avec_historique(self):
        CONTENU.update(taches=10, heures_saisies=Decimal("148.50"), developpeurs=3, feuilles_approuvees=2)

    # ----- Écran 42 · Modifier le projet -----

    def test_42_formulaire_prerempli(self):
        self.avec_historique()
        html = self.client.get(reverse("projet_modifier", args=[self.projet.pk])).content.decode()
        self.assertIn("<title>Modifier le projet · PRJ-2026-014 · LAG Inc.</title>", html)
        self.assertIn('aria-current="page">Modifier</span>', html)
        self.assertIn(">Modifier le projet</h1>", html)
        self.assertIn("PRJ-2026-014 · seul le gestionnaire responsable peut modifier ces informations.", html)
        # Onglet Projets actif, comme sur le PNG
        self.assertIn(f'href="{reverse("projets_liste")}" aria-current="page">Projets</a>', html)
        # 1. Identification : code en lecture seule, nom, description
        self.assertIn('class="lag-pm__code" role="textbox" aria-readonly="true"', html)
        self.assertIn("Le code est unique et ne peut pas être modifié.", html)
        self.assertNotIn('name="code_projet"', html)
        self.assertIn('Nom <span aria-hidden="true">*</span>', html)
        self.assertIn('value="Portail client LAG"', html)
        self.assertIn("de suivre leurs demandes et leurs factures.</textarea>", html)
        # 2. État et budget
        self.assertIn('value="ACTIF" checked', html)
        self.assertNotIn('value="TERMINE" checked', html)
        self.assertIn("Un projet Terminé reste consultable mais n'accepte plus de saisie.", html)
        self.assertIn('value="240"', html)
        # 3. Calendrier
        self.assertIn('value="2026-09-07"', html)
        self.assertIn('value="2026-12-18"', html)
        self.assertIn(">Enregistrer les modifications</button>", html)
        # Colonne de droite : contenu du projet et suppression
        self.assertIn("<dt>Tâches et sous-tâches</dt><dd>10</dd>", html)
        self.assertIn("<dt>Heures saisies</dt><dd>148,5 h</dd>", html)
        self.assertIn("<dt>Développeurs affectés</dt><dd>3</dd>", html)
        self.assertIn("<dt>Feuilles approuvées</dt><dd>Oui, verrouillées</dd>", html)
        self.assertIn("Gestionnaire responsable : <strong>Mickael Brassard</strong>", html)
        self.assertIn(f'href="{reverse("projet_supprimer", args=[self.projet.pk])}">Supprimer ce projet…</a>', html)
        self.assertNotIn("data-modale-serveur", html)

    def test_42_erreurs(self):
        donnees = {"titre": "", "description": "", "statut": "ACTIF", "heures_estimees_totales": "-3",
                   "date_debut": "2026-11-09", "date_echeance": "2026-10-30"}
        html = self.client.post(reverse("projet_modifier", args=[self.projet.pk]), donnees).content.decode()
        self.assertIn("Les modifications n'ont pas été enregistrées.", html)
        self.assertIn('id="erreur-titre" role="alert"', html)
        self.assertIn("lag-np__unite lag-np__unite--erreur", html)
        self.assertIn('value="-3"', html)

    def test_42_passer_a_termine(self):
        html = self.client.get(reverse("projet_modifier", args=[self.projet.pk]) + "?etat=TERMINE").content.decode()
        self.assertIn('value="TERMINE" checked', html)
        self.assertNotIn('value="ACTIF" checked', html)
        self.assertIn("État passé à Terminé. Enregistrez pour confirmer", html)

    def test_projet_en_attente_coche(self):
        html = self.client.get(reverse("projet_modifier", args=[self.vide.pk])).content.decode()
        self.assertIn('value="EN_ATTENTE" checked', html)

    def test_arborescence_mene_a_l_ecran_42(self):
        html = self.client.get(reverse("projet_arborescence", args=[self.projet.pk])).content.decode()
        self.assertIn(f'<a class="lag-bouton-clair" href="{reverse("projet_modifier", args=[self.projet.pk])}">Modifier le projet</a>', html)

    # ----- Écran 42 · gestionnaire changé par l'administrateur (décision D9) -----

    def test_42_sans_champ_gestionnaire_pour_le_gestionnaire(self):
        html = self.client.get(reverse("projet_modifier", args=[self.projet.pk])).content.decode()
        self.assertNotIn('name="gestionnaire"', html)
        self.assertIn("Gestionnaire responsable : <strong>Mickael Brassard</strong>", html)

    def test_42_admin_choisit_le_gestionnaire(self):
        luis = Utilisateur.objects.create_user(
            "luis.andre@lag.example", MOT_DE_PASSE_TEST, first_name="Luis", last_name="André",
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE))
        Utilisateur.objects.create_user(
            "mark.carney@lag.example", MOT_DE_PASSE_TEST, first_name="Mark", last_name="Carney", is_active=False,
            role=Role.objects.get(code_role=Role.Code.GESTIONNAIRE))
        CONTENU["admin"] = True
        html = self.client.get(reverse("projet_modifier", args=[self.projet.pk])).content.decode()
        self.assertIn('for="id_gestionnaire">Gestionnaire responsable <span aria-hidden="true">*</span></label>', html)
        self.assertIn('<select class="lag-champ" id="id_gestionnaire" name="gestionnaire" required', html)
        self.assertIn(f'<option value="{self.mickael.pk}" selected>Mickael Brassard</option>', html)
        self.assertIn(f'<option value="{luis.pk}">Luis André</option>', html)
        self.assertIn("PRJ-2026-014 · en tant qu'administrateur, vous pouvez aussi changer le gestionnaire responsable.", html)
        self.assertNotIn("Mark Carney", html)  # compte inactif
        self.assertNotIn("Julien Zongo</option>", html)  # pas gestionnaire
        self.assertIn("Réservé à l'administrateur. Réaffectez les projets d'un gestionnaire avant de le désactiver", html)
        # Le champ est dans la section 1, avant la section 2
        self.assertLess(html.index('name="gestionnaire"'), html.index(">État et budget</legend>"))

    def test_42_admin_gestionnaire_invalide(self):
        CONTENU["admin"] = True
        donnees = {"titre": "Portail client LAG", "description": "", "statut": "ACTIF", "heures_estimees_totales": "240",
                   "date_debut": "2026-09-07", "date_echeance": "2026-12-18", "gestionnaire": str(self.julien.pk)}
        html = self.client.post(reverse("projet_modifier", args=[self.projet.pk]), donnees).content.decode()
        self.assertIn("Les modifications n'ont pas été enregistrées.", html)
        self.assertIn('href="#id_gestionnaire">Gestionnaire', html)
        self.assertIn('class="lag-champ lag-champ--erreur" id="id_gestionnaire"', html)
        self.assertIn('aria-describedby="erreur-gestionnaire aide-gestionnaire" aria-invalid="true"', html)
        self.assertIn('id="erreur-gestionnaire" role="alert"', html)

    # ----- Écran 43 · Suppression refusée -----

    def test_43_suppression_refusee(self):
        self.avec_historique()
        CONTENU["motif_refus"] = ("Ce projet contient des heures saisies, dont des feuilles approuvées et verrouillées, "
                                  "qui doivent être conservées. Passez plutôt le projet à l'état Terminé.")
        html = self.client.get(reverse("projet_supprimer", args=[self.projet.pk])).content.decode()
        self.assertIn('open aria-modal="true"', html)
        self.assertIn("data-fond-modale", html)
        self.assertIn(">Supprimer le projet PRJ-2026-014 ?</h2>", html)
        self.assertIn("<strong>Portail client LAG</strong>", html)
        self.assertIn("<span>Gestionnaire : Mickael Brassard</span>", html)
        self.assertIn('class="lag-pm-dialogue__faits"><div><dt>Tâches et sous-tâches</dt><dd>10</dd>', html.replace("\n  ", ""))
        self.assertIn("<strong>Suppression impossible.</strong> Ce projet contient des heures saisies", html)
        u_retour = reverse("projet_modifier", args=[self.projet.pk])
        self.assertIn(f'href="{u_retour}" data-fermer-modale>Fermer</a>', html)
        self.assertIn(f'href="{u_retour}?etat=TERMINE">Passer à Terminé</a>', html)
        self.assertNotIn(">Supprimer le projet</button>", html)
        # Le formulaire de l'écran 42 reste derrière la fenêtre
        self.assertIn('id="formulaire-projet"', html)
        self.assertIn("js/projet_modifier.js", html)

    # ----- Écran 44 · Suppression de projet -----

    def test_44_projet_vide(self):
        CONTENU.update(taches=0, heures_saisies=Decimal("0"), developpeurs=0, feuilles_approuvees=0)
        html = self.client.get(reverse("projet_supprimer", args=[self.vide.pk])).content.decode()
        self.assertIn(">Supprimer le projet PRJ-2026-022 ?</h2>", html)
        self.assertIn("<strong>Plateforme de formation interne</strong>", html)
        self.assertIn("<dt>Tâches et sous-tâches</dt><dd>0</dd>", html)
        self.assertIn("<dt>Heures saisies</dt><dd>0 h</dd>", html)
        self.assertIn("<dt>Développeurs affectés</dt><dd>0</dd>", html)
        self.assertIn("<dt>Feuilles approuvées</dt><dd>Aucune</dd>", html)
        self.assertIn("Ce projet ne contient ni tâche ni heure saisie. Sa suppression est définitive", html)
        self.assertIn(f'<form method="post" action="{reverse("projet_supprimer", args=[self.vide.pk])}">', html)
        self.assertIn('<button class="lag-bouton-rouge" type="submit">Supprimer le projet</button>', html)
        self.assertNotIn("Suppression impossible.", html)
        self.assertIn('value="EN_ATTENTE" checked', html)

    # ----- Modifier une tâche (mise en page de l'écran 27) -----

    def test_modifier_la_tache(self):
        html = self.client.get(reverse("tache_modifier", args=[self.tache.pk])).content.decode()
        self.assertIn("<title>Modifier la tâche · PRJ-2026-014 · LAG Inc.</title>", html)
        self.assertIn(">Modifier la tâche</h1>", html)
        self.assertIn(f'href="{reverse("projets_liste")}" aria-current="page">Projets</a>', html)
        self.assertIn('lag-nouvelle__legende"><span class="lag-nouvelle__numero" aria-hidden="true">1</span>Identification', html)
        self.assertIn('lag-nouvelle__numero" aria-hidden="true">2</span>Planification', html)
        self.assertIn('value="Gestion des rôles"', html)
        self.assertIn('value="28"', html)
        self.assertIn("1 · Développement", html)
        self.assertIn('<output class="lag-nouvelle__code" aria-labelledby="libelle-code">1.1</output>', html)
        self.assertIn("Déjà saisi sur cette tâche : <strong>12,5 h</strong>", html)
        self.assertIn(">Enregistrer les modifications</button>", html)
        self.assertIn(f'href="{reverse("tache_affectations", args=[self.tache.pk])}"', html)
        # Ni statut ni équipe dans ce formulaire
        self.assertNotIn('name="statut_tache"', html)
        self.assertNotIn('name="developpeurs"', html)

    def test_fiche_de_tache_mene_a_modifier(self):
        html = self.client.get(reverse("tache_detail", args=[self.tache.pk])).content.decode()
        self.assertIn(f'href="{reverse("tache_modifier", args=[self.tache.pk])}"', html)
        self.client.force_login(self.julien)
        html = self.client.get(reverse("tache_detail", args=[self.tache.pk])).content.decode()
        self.assertNotIn(reverse("tache_modifier", args=[self.tache.pk]), html)

    def test_aucun_tiret_long_ni_moyen_dans_les_fichiers_de_la_carte(self):
        racine = Path(settings.BASE_DIR)
        for nom in ["templates/projets/projet_modifier.html", "templates/projets/projet_supprimer.html",
                    "templates/projets/tache_modifier.html", "templates/projets/partials/projet_modifier_formulaire.html",
                    "templates/projets/partials/contenu_projet.html", "templates/projets/tache_detail.html",
                    "templates/base.html", "static/css/projet_modifier.css", "static/js/projet_modifier.js",
                    "projets/tests_ecrans_modifier.py"]:
            texte = (racine / nom).read_text(encoding="utf-8")
            self.assertNotIn(chr(0x2014), texte, nom)  # tiret long
            self.assertNotIn(chr(0x2013), texte, nom)  # tiret moyen
