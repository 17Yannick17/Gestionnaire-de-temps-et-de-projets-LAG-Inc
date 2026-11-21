"""
Droits d'accès à la feuille de temps et aux approbations (carte A1, Sprint 4).

- Saisir et soumettre : le développeur, pour ses propres feuilles (énoncé 2.1 B, US-30 à 38).
- Approuver ou refuser : le gestionnaire du projet de la feuille ou l'admin (US-41, US-71, énoncé 2.2).
- Consulter le détail d'une feuille : les mêmes, plus l'employé à qui elle appartient.
"""

from projets.acces import est_admin, est_gestionnaire


def peut_voir_approbations(utilisateur):
    return est_admin(utilisateur) or est_gestionnaire(utilisateur)


def peut_traiter_feuille(utilisateur, feuille):
    # Droit lié au projet de CETTE feuille : un autre gestionnaire ne peut ni l'approuver ni la refuser.
    return est_admin(utilisateur) or feuille.projet.gestionnaire_id == utilisateur.pk


def peut_consulter_feuille(utilisateur, feuille):
    return peut_traiter_feuille(utilisateur, feuille) or feuille.employe_id == utilisateur.pk
