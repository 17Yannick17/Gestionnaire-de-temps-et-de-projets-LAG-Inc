"""
Données fictives pour la vue des tâches (carte J4a).

Les tâches sont de vraies instances de Projet, Tache, Affectation et Utilisateur, non enregistrées :
rien n'est écrit dans MySQL. Elles portent exactement les noms du contrat C0 (section 4),
pour que la vraie vue (cartes Y4 et J4b) remplace cette liste sans changer le gabarit :
  - nom_tache, statut_tache, get_statut_tache_display, heures_estimees, date_echeance ;
  - projet.code_projet, projet.titre ;
  - tache_parente (ou None) ;
  - affectations_actives : liste des affectations dont est_active est vrai, préparée par Y4.
Triées par code de projet, puis par nom de tâche.
"""

from datetime import date
from decimal import Decimal

from comptes.models import Utilisateur

from .models import Affectation, Projet, Tache


def _personne(prenom, nom):
    return Utilisateur(first_name=prenom, last_name=nom)


def taches_fictives():
    """Renvoie une liste de tâches inspirée de la maquette v5 (écran 15)."""
    portail = Projet(id_projet=14, code_projet="PRJ-2026-014", titre="Portail client LAG")
    intranet = Projet(id_projet=21, code_projet="PRJ-2026-021", titre="Refonte intranet")
    authentification = Tache(nom_tache="Module authentification", projet=portail)

    julien = _personne("Julien", "Zongo")
    abdoul = _personne("Abdoul", "Zongo")
    yannick = _personne("Yannick", "Hien")
    arda = _personne("Arda", "Guler")

    lignes = [
        # (nom, projet, parent, statut, heures estimées, échéance, responsables)
        ("Écran de connexion", portail, authentification, Tache.Statut.TERMINEE, "12", date(2026, 11, 3), [julien]),
        ("Gestion des rôles", portail, authentification, Tache.Statut.EN_REVISION, "28", date(2026, 11, 13), [julien, abdoul]),
        ("Module tableau de bord", portail, None, Tache.Statut.ACTIVE, "60", date(2026, 11, 27), [julien, yannick]),
        ("Inventaire des contenus", intranet, None, Tache.Statut.EN_ATTENTE, "8", None, []),
        ("Maquettes intranet", intranet, None, Tache.Statut.ACTIVE, "20", date(2026, 11, 20), [julien, arda]),
    ]

    taches = []
    for nom, projet, parent, statut, estimees, echeance, responsables in lignes:
        tache = Tache(
            nom_tache=nom,
            projet=projet,
            tache_parente=parent,
            statut_tache=statut,
            heures_estimees=Decimal(estimees),
            date_echeance=echeance,
        )
        tache.affectations_actives = [
            Affectation(tache=tache, utilisateur=personne, est_active=True) for personne in responsables
        ]
        taches.append(tache)
    return taches
