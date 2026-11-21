
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from comptes.models import Role, Utilisateur
from projets.models import Projet, Tache
from projets.services import creer_tache, affecter
from temps.models import FeuilleTemps, SaisieTemps
from temps.services import enregistrer_saisies


class Command(BaseCommand):
    help = "Créer les données de démonstration du Sprint 4"

    @transaction.atomic
    def handle(self, *args, **options):

        # 1. Trouver un gestionnaire actif
        gestionnaire = Utilisateur.objects.filter(
            role__code_role=Role.Code.GESTIONNAIRE,
            is_active=True
        ).first()

        # Trouver jusqu'à deux développeurs actifs
        developpeurs = list(
            Utilisateur.objects.filter(
                role__code_role=Role.Code.DEVELOPPEUR,
                is_active=True
            ).order_by("pk")[:2]
        )

        if gestionnaire is None or not developpeurs:
            raise CommandError(
                "Il faut au moins un gestionnaire et "
                "un développeur actifs dans la base."
            )

        # 2. Créer ou récupérer le projet de démonstration
        projet, cree = Projet.objects.get_or_create(
            code_projet="DEMO-S4",
            defaults={
                "titre": "Démonstration Sprint 4",
                "gestionnaire": gestionnaire
            }
        )

        # Respecter le gestionnaire du projet existant
        gestionnaire = projet.gestionnaire

        if (
            not gestionnaire.is_active
            or gestionnaire.role.code_role != Role.Code.GESTIONNAIRE
        ):
            raise CommandError(
                "Le gestionnaire du projet DEMO-S4 est invalide."
            )

        # 3. Fonction pour éviter de dupliquer les tâches
        def obtenir_tache(nom, parent=None, heures=4):

            tache = Tache.objects.filter(
                projet=projet,
                nom_tache=nom,
                tache_parente=parent
            ).first()

            if tache is None:
                tache = creer_tache(
                    acteur=gestionnaire,
                    projet=projet,
                    nom_tache=nom,
                    parent=parent,
                    heures_estimees=heures
                )

            return tache

        # 4. Créer les tâches et sous-tâches
        parent = obtenir_tache(
            "Interface de démonstration",
            heures=12
        )

        enfant = obtenir_tache(
            "Créer les formulaires",
            parent=parent,
            heures=6
        )

        autre = obtenir_tache(
            "Vérifier les données",
            heures=5
        )

        # 5. Affecter les développeurs
        dev1 = developpeurs[0]
        dev2 = developpeurs[-1]

        affecter(
            acteur=gestionnaire,
            tache=enfant,
            developpeur=dev1
        )

        affecter(
            acteur=gestionnaire,
            tache=autre,
            developpeur=dev2
        )

        # 6. Trouver le lundi de la semaine actuelle
        aujourd_hui = timezone.localdate()

        lundi = aujourd_hui - timedelta(
            days=aujourd_hui.weekday()
        )

        annee, semaine, _ = lundi.isocalendar()

        # 7. Préparer les heures de démonstration
        exemples = [
            (dev1, enfant, "2"),
            (dev2, autre, "1.5")
        ]

        for employe, tache, heures in exemples:

            # Ne pas modifier une saisie déjà existante
            existe = SaisieTemps.objects.filter(
                feuille__employe=employe,
                feuille__projet=projet,
                feuille__annee=annee,
                feuille__semaine_numero=semaine,
                tache=tache,
                date_saisie=lundi
            ).exists()

            if existe:
                continue

            # Ne pas modifier une feuille déjà soumise
            feuille_verrouillee = FeuilleTemps.objects.filter(
                employe=employe,
                projet=projet,
                annee=annee,
                semaine_numero=semaine,
                statut__in=[
                    FeuilleTemps.Statut.SOUMISE,
                    FeuilleTemps.Statut.APPROUVEE
                ]
            ).exists()

            if feuille_verrouillee:
                continue

            # Enregistrer les heures avec le service Y2
            enregistrer_saisies(
                employe=employe,
                annee=annee,
                semaine=semaine,
                saisies=[
                    {
                        "tache": tache,
                        "date": lundi,
                        "heures": heures,
                        "note": "Démonstration Sprint 4"
                    }
                ]
            )

        # 8. Afficher le résultat
        self.stdout.write(
            self.style.SUCCESS(
                f"Démonstration prête : {projet.code_projet}"
            )
        )

        self.stdout.write(
            f"Projet : {projet.titre}"
        )

        self.stdout.write(
            f"Semaine ISO : {annee}-{semaine}"
        )
