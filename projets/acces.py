"""
Droits d'accès aux projets et aux tâches (carte A1, Sprint 4).

Énoncé, section 2.2 :
- Administrateur : accès complet.
- Gestionnaire : accès complet sur les projets qu'il a créés, lecture seule sur les autres projets.
- Développeur : visualisation des seules tâches auxquelles il est affecté.

Les vues appellent ces fonctions ; un refus lève PermissionDenied, donc la page templates/403.html.
"""

from django.core.exceptions import PermissionDenied

from comptes.models import Role


def est_admin(utilisateur):
    # Le superutilisateur Django (createsuperuser) compte aussi comme administrateur.
    return utilisateur.is_superuser or utilisateur.role.code_role == Role.Code.ADMIN


def est_gestionnaire(utilisateur):
    return utilisateur.role.code_role == Role.Code.GESTIONNAIRE


def peut_modifier_projet(utilisateur, projet):
    """Créer une tâche, changer un statut, affecter un développeur : le gestionnaire du projet ou l'admin."""
    return est_admin(utilisateur) or projet.gestionnaire_id == utilisateur.pk


def peut_consulter_projet(utilisateur, projet):
    """Arborescence, Kanban : tout gestionnaire (lecture seule hors de ses projets) ou l'admin."""
    # Le paramètre « projet » n'est pas utilisé aujourd'hui : on le garde pour que les fonctions de droits
    # aient la même forme et que la règle puisse devenir « par projet » sans modifier les vues.
    return est_admin(utilisateur) or est_gestionnaire(utilisateur)


def peut_consulter_tache(utilisateur, tache):
    """Fiche d'une tâche : comme le projet, plus le développeur affecté à cette tâche (affectation active)."""
    if peut_consulter_projet(utilisateur, tache.projet):
        return True
    # Sinon : seul un développeur dont l'affectation est encore active peut voir la tâche (affectation retirée = refus).
    return tache.affectations.filter(utilisateur=utilisateur, est_active=True).exists()


def exiger(autorise, message):
    """Refuse l'accès (page 403 avec ce message) si la condition est fausse."""
    if not autorise:
        raise PermissionDenied(message)


def peut_gerer_modeles(utilisateur):
    """Onglet Modèles, enregistrer un modèle : les gestionnaires et l'admin (Sprint 5, US-19 à 21)."""
    return est_admin(utilisateur) or est_gestionnaire(utilisateur)


def peut_supprimer_modele(utilisateur, modele):
    """Supprimer un modèle : le gestionnaire qui l'a créé, ou l'admin (US-24, décision D12)."""
    return est_admin(utilisateur) or modele.gestionnaire_id == utilisateur.pk
