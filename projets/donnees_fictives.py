"""
Données fictives pour l'écran « Mes tâches » (carte J4a).

Les tâches sont de vraies instances de Tache et de Projet, non enregistrées :
le gabarit lit donc exactement les mêmes champs que lorsqu'il recevra les vraies
données de la base (carte J4b). Rien n'est écrit dans MySQL.

Contrat avec la vue réelle (cartes Y4 et J4b) : le gabarit projets/taches_liste.html
attend une variable « taches », une liste de Tache dont chacune porte :
  - nom_tache, statut_tache (et get_statut_tache_display), heures_estimees ;
  - projet.code_projet, projet.titre ;
  - heures_consommees : somme des heures saisies sur la tâche, par exemple
    Tache.objects.select_related("projet").annotate(
        heures_consommees=Coalesce(Sum("saisies_temps__heures_travaillees"), Decimal("0"))
    )
  - code (facultatif) : numéro de la tâche dans l'arborescence, ex. « 2.1.2 ».
"""

from decimal import Decimal

from .models import Projet, Tache


def taches_fictives():
    """Renvoie les quatre tâches de la maquette v5 (écran 15 Mes tâches)."""
    portail = Projet(id_projet=14, code_projet="PRJ-2026-014", titre="Portail client LAG")
    intranet = Projet(id_projet=21, code_projet="PRJ-2026-021", titre="Refonte intranet")

    lignes = [
        ("2.1.2", "Gestion des rôles", portail, Tache.Statut.EN_REVISION, "28", "33"),
        ("2.2", "Module tableau de bord", portail, Tache.Statut.ACTIVE, "60", "51.5"),
        ("1.3", "Maquettes intranet", intranet, Tache.Statut.ACTIVE, "20", "15"),
        ("2.1.1", "Écran de connexion", portail, Tache.Statut.TERMINEE, "12", "14"),
    ]

    taches = []
    for code, nom, projet, statut, estimees, consommees in lignes:
        tache = Tache(
            nom_tache=nom,
            projet=projet,
            statut_tache=statut,
            heures_estimees=Decimal(estimees),
        )
        tache.code = code
        tache.heures_consommees = Decimal(consommees)
        taches.append(tache)
    return taches
