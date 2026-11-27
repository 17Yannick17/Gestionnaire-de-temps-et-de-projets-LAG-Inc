"""
Écrans de la carte J3 du Sprint 5, fidèles à la maquette v3 :
24 Modèles (liste, aperçu, suppression avec saisie du code), section 4 « Modèle » de l'écran 25 Nouveau projet,
et « Enregistrer comme modèle » depuis l'arborescence (sans PNG).

Un modèle est un Projet avec est_template=True (code « MOD-WEB »), proposition faite à Yannick pour Y3.
Les routes du Sprint 5 (carte A1) sont simulées aux adresses et sous les noms proposés : ces vues de test rendent
les vrais gabarits avec les variables proposées pour le contrat (modeles, modele_choisi, modele, erreur_code ; projet).
"""

from pathlib import Path

from django.conf import settings
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import path, reverse

from comptes.models import Role, Utilisateur
from config.urls import urlpatterns as routes_depot

from .forms import ProjetForm
from .models import Projet, Tache
from .templatetags.projet_vues import structure_modele

MOT_DE_PASSE_TEST = "motdepasse-test-j3"


def _modeles():
    return list(Projet.objects.filter(est_template=True).select_related("gestionnaire").order_by("pk"))


def _contexte_liste(request):
    modeles = _modeles()
    choisi = next((m for m in modeles if str(m.pk) == request.GET.get("modele")), modeles[0] if modeles else None)
    return {"modeles": modeles, "modele_choisi": choisi}


def _modeles_liste(request):
    return render(request, "projets/modeles.html", _contexte_liste(request))


def _modele_supprimer(request, modele_id):
    modele = get_object_or_404(Projet, pk=modele_id, est_template=True)
    contexte = {**_contexte_liste(request), "modele": modele}
    if request.method == "POST":
        contexte["erreur_code"] = "Le code saisi ne correspond pas au code du modèle."
    return render(request, "projets/modele_supprimer.html", contexte)


def _projet_modele(request, projet_id):
    return render(request, "projets/projet_modele.html", {"projet": get_object_or_404(Projet, pk=projet_id)})


# Routes du Sprint 5 telles que proposées pour le contrat A1 (dans projets/urls.py, donc sous /projets/).
# Vues simulées placées AVANT les routes du dépôt : Django prend la première adresse qui correspond,
# donc ces tests gardent leurs vues simulées même quand les vraies vues existent (carte A1).
urlpatterns = [
    path("projets/modeles/", _modeles_liste, name="modeles_liste"),
    path("projets/modeles/<int:modele_id>/supprimer/", _modele_supprimer, name="modele_supprimer"),
    path("projets/<int:projet_id>/modele/", _projet_modele, name="projet_modele"),
] + list(routes_depot)


@override_settings(ROOT_URLCONF="projets.tests_ecrans_modeles")
class EcransModelesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        role_gestionnaire = Role.objects.get(code_role=Role.Code.GESTIONNAIRE)
        cls.mickael = Utilisateur.objects.create_user("mickael.brassard@lag.example", MOT_DE_PASSE_TEST,
                                                      first_name="Mickael", last_name="Brassard", role=role_gestionnaire)
        cls.luis = Utilisateur.objects.create_user("luis.andre@lag.example", MOT_DE_PASSE_TEST,
                                                   first_name="Luis", last_name="André", role=role_gestionnaire)
        cls.web = Projet.objects.create(code_projet="MOD-WEB", titre="Projet web standard", gestionnaire=cls.mickael,
                                        est_template=True)
        for lot, sous_taches in [("Analyse", ["Ateliers client", "Spécifications"]),
                                 ("Développement", ["Back-end", "Front-end", "Intégration"]),
                                 ("Tests et déploiement", [])]:
            parent = Tache.objects.create(projet=cls.web, nom_tache=lot)
            for nom in sous_taches:
                Tache.objects.create(projet=cls.web, nom_tache=nom, tache_parente=parent)
        cls.erp = Projet.objects.create(code_projet="MOD-ERP", titre="Intégration ERP", gestionnaire=cls.luis, est_template=True)
        cls.projet = Projet.objects.create(code_projet="PRJ-2026-014", titre="Portail client LAG", gestionnaire=cls.mickael,
                                           heures_estimees_totales=240)
        Tache.objects.create(projet=cls.projet, nom_tache="Analyse")

    def setUp(self):
        self.client.force_login(self.mickael)

    # ----- Structure d'un modèle -----

    def test_structure_comme_la_maquette(self):
        structure = structure_modele(self.web)
        self.assertEqual(structure["nombre"], 8)
        self.assertEqual(structure["niveaux"], 2)
        self.assertEqual([ligne["libelle"] for ligne in structure["lignes"]], [
            "1 · Analyse", "1.1 Ateliers client", "1.2 Spécifications", "2 · Développement", "2.1 Back-end",
            "2.2 Front-end", "2.3 Intégration", "3 · Tests et déploiement"])
        self.assertEqual(structure_modele(self.erp), {"lignes": [], "nombre": 0, "niveaux": 0})

    # ----- Écran 24 · Modèles -----

    def test_24_liste_et_apercu(self):
        html = self.client.get(reverse("modeles_liste")).content.decode()
        self.assertIn("<title>Modèles de projets · LAG Inc.</title>", html)
        self.assertIn("Gestion de projets · 2 modèles", html)
        self.assertIn(">Modèles de projets</h1>", html)
        self.assertIn("Structures de tâches réutilisables", html)
        self.assertIn(f'href="{reverse("projet_creer")}">+ Créer un projet</a>', html)
        self.assertIn(f'href="{reverse("modeles_liste")}" aria-current="page">Modèles</a>', html)
        self.assertIn(">Modèles disponibles</h2>", html)
        self.assertIn("Vous pouvez supprimer seulement vos propres modèles.", html)
        self.assertIn('<span class="lag-mod-code">MOD-WEB</span>', html)
        self.assertIn("<span>8 tâches · 2 niveaux</span>", html)
        self.assertIn("<span>0 tâche · 0 niveau</span>", html)
        # Ses modèles : Supprimer ; ceux des autres : Lecture seule
        self.assertIn(f'href="{reverse("modele_supprimer", args=[self.web.pk])}" aria-label="Supprimer MOD-WEB">Supprimer</a>', html)
        self.assertNotIn(reverse("modele_supprimer", args=[self.erp.pk]), html)
        self.assertEqual(html.count('<span class="lag-mod-lecture">Lecture seule</span>'), 1)
        self.assertIn(f'href="{reverse("projet_creer")}?modele={self.web.pk}" aria-label="Créer un projet avec MOD-WEB">Créer un projet</a>', html)
        # Aperçu du premier modèle
        self.assertIn('class="lag-mod-ligne lag-mod-ligne--choisie"', html)
        self.assertIn('<span class="lag-mod-apercu__code">MOD-WEB</span>', html)
        self.assertIn("Créé par Mickael Brassard", html)
        self.assertIn('lag-mod-arbre__ligne--lot" style="--niveau: 0">1 · Analyse</li>', html)
        self.assertIn('lag-mod-arbre__ligne--sous" style="--niveau: 1">1.1 Ateliers client</li>', html)
        self.assertIn(">Créer un projet avec ce modèle</a>", html)
        self.assertNotIn("data-modale-serveur", html)

    def test_24_apercu_d_un_autre_modele(self):
        html = self.client.get(reverse("modeles_liste") + f"?modele={self.erp.pk}").content.decode()
        self.assertIn('<span class="lag-mod-apercu__code">MOD-ERP</span>', html)
        self.assertIn("Créé par Luis André", html)
        self.assertIn("Ce modèle ne contient aucune tâche.", html)

    def test_24_aucun_modele(self):
        Tache.objects.filter(projet__est_template=True, tache_parente__isnull=False).delete()
        Tache.objects.filter(projet__est_template=True).delete()
        Projet.objects.filter(est_template=True).delete()
        html = self.client.get(reverse("modeles_liste")).content.decode()
        self.assertIn("Gestion de projets · 0 modèle", html)
        self.assertIn("Aucun projet n'a encore été enregistré comme modèle.", html)
        self.assertNotIn("lag-mod-apercu", html)

    def test_24_fenetre_de_suppression(self):
        html = self.client.get(reverse("modele_supprimer", args=[self.web.pk])).content.decode()
        self.assertIn('open aria-modal="true"', html)
        self.assertIn(">Supprimer le modèle <span class=\"lag-mod-insecable\">MOD-WEB</span> ?</h2>", html)
        self.assertIn("Cette action est définitive et ne peut pas être annulée. Les projets déjà créés à partir de ce modèle ne sont pas modifiés.", html)
        self.assertIn('Pour confirmer, saisissez le code du modèle : <strong class="lag-mod-dialogue__code">MOD-WEB</strong>', html)
        self.assertIn('data-confirmer-code="MOD-WEB"', html)
        self.assertIn('name="code"', html)
        self.assertIn("Le bouton de suppression s'active seulement si le code saisi correspond exactement.", html)
        self.assertIn(">Supprimer définitivement</button>", html)
        self.assertIn(f'href="{reverse("modeles_liste")}" data-fermer-modale>Annuler</a>', html)
        # La liste reste derrière, onglet Modèles actif
        self.assertIn(">Modèles disponibles</h2>", html)
        self.assertIn(f'href="{reverse("modeles_liste")}" aria-current="page">Modèles</a>', html)

    def test_24_code_refuse(self):
        html = self.client.post(reverse("modele_supprimer", args=[self.web.pk]), {"code": "MOD-W"}).content.decode()
        self.assertIn('id="erreur-code" role="alert">Le code saisi ne correspond pas au code du modèle.</p>', html)
        self.assertIn('aria-invalid="true"', html)

    # ----- Écran 25 · section Modèle -----

    def ecran_25(self, adresse):
        requete = RequestFactory().get(adresse)
        requete.user = self.mickael
        return render_to_string("projets/projet_creer.html", {"form": ProjetForm(), "modeles": _modeles()}, request=requete)

    def test_25_modele_choisi_par_l_adresse(self):
        html = self.ecran_25(f"/projets/creer/?modele={self.web.pk}")
        self.assertIn('<span class="lag-np__numero" aria-hidden="true">4</span><span>Modèle <span class="lag-np__facultatif">(facultatif)</span></span>', html)
        self.assertIn(">Créer à partir d'un modèle</label>", html)
        self.assertIn('<option value="">Aucun modèle</option>', html)
        self.assertIn(f'<option value="{self.web.pk}" selected>MOD-WEB · Projet web standard</option>', html)
        self.assertIn(f'<option value="{self.erp.pk}">MOD-ERP · Intégration ERP</option>', html)
        self.assertIn('name="enregistrer_modele" value="1"', html)
        self.assertIn("Enregistrer aussi ce projet comme modèle", html)
        # Aperçu : MOD-WEB visible, les autres cachés
        self.assertIn(f'data-apercu-modele="{self.web.pk}">', html)
        self.assertIn(f'data-apercu-modele="{self.erp.pk}" hidden>', html)
        self.assertIn('data-apercu-modele="" hidden>', html)
        self.assertIn("8 tâches · 2 niveaux · estimations reprises du modèle", html)
        self.assertIn("<strong>Copie indépendante.</strong>", html)
        self.assertIn("js/modeles.js", html)

    def test_25_sans_modele(self):
        html = self.ecran_25("/projets/creer/")
        self.assertIn('data-apercu-modele="">', html)
        self.assertIn("Aucun modèle choisi", html)
        self.assertNotIn(" selected>MOD-", html)

    # ----- Enregistrer comme modèle (arborescence) -----

    def test_arborescence_ouvre_la_fenetre(self):
        html = self.client.get(reverse("projet_arborescence", args=[self.projet.pk])).content.decode()
        u_modele = reverse("projet_modele", args=[self.projet.pk])
        self.assertIn(f'href="{u_modele}" data-ouvrir-modele="dialogue-modele">Enregistrer comme modèle</a>', html)
        self.assertIn('<dialog class="lag-mod-dialogue" id="dialogue-modele"', html)
        self.assertIn(">Enregistrer <span class=\"lag-mod-insecable\">PRJ-2026-014</span> comme modèle ?</h2>", html)
        self.assertIn(f'<form method="post" action="{u_modele}" novalidate>', html)
        self.assertIn('name="code_projet"', html)
        self.assertIn('value="Portail client LAG"', html)
        self.assertIn("(1 tâche sur 1 niveau, avec les estimations)", html)
        self.assertIn(">Enregistrer le modèle</button>", html)
        self.assertNotIn("{#", html)  # aucun commentaire de gabarit affiché comme du texte

    def test_page_de_secours(self):
        html = self.client.get(reverse("projet_modele", args=[self.projet.pk])).content.decode()
        self.assertIn(">Enregistrer comme modèle</h1>", html)
        self.assertIn(f'href="{reverse("projets_liste")}" aria-current="page">Projets</a>', html)
        self.assertIn(">Enregistrer <span class=\"lag-mod-insecable\">PRJ-2026-014</span> comme modèle ?</h2>", html)

    def test_projets_mene_aux_modeles(self):
        html = self.client.get(reverse("projets_liste")).content.decode()
        self.assertIn(f'<a class="lag-bouton-clair" href="{reverse("modeles_liste")}">Créer depuis un modèle</a>', html)

    def test_aucun_tiret_long_ni_moyen_dans_les_fichiers_de_la_carte(self):
        racine = Path(settings.BASE_DIR)
        for nom in ["templates/projets/modeles.html", "templates/projets/modele_supprimer.html",
                    "templates/projets/projet_modele.html", "templates/projets/projet_creer.html",
                    "templates/projets/arborescence.html", "templates/projets/projets_liste.html",
                    "templates/projets/partials/arbre_modele.html", "templates/projets/partials/enregistrer_modele.html",
                    "templates/projets/partials/projet_vues.html", "templates/base.html", "static/css/modeles.css",
                    "static/js/modeles.js", "projets/templatetags/projet_vues.py", "projets/tests_ecrans_modeles.py"]:
            texte = (racine / nom).read_text(encoding="utf-8")
            self.assertNotIn(chr(0x2014), texte, nom)  # tiret long
            self.assertNotIn(chr(0x2013), texte, nom)  # tiret moyen
