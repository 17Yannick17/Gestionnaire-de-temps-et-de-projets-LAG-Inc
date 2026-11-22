# Contrat des écrans — Sprint 4

Ce document complète le contrat C0. Il fixe, pour chaque écran du Sprint 4, l'adresse, le nom de la route, le gabarit, les droits d'accès et les données envoyées au gabarit. Pour changer un nom ci-dessous, on modifie d'abord ce fichier, dans la même PR que le code.

Légende : les données marquées **A1** et **A2** sont envoyées ; les autres arrivent avec la carte indiquée. En attendant, les gabarits peuvent utiliser des données fictives portant exactement ces noms.

---

## 1. Droits d'accès (énoncé 2.2)

| Action | Qui |
|---|---|
| Consulter la fiche d'une tâche, l'arborescence et le Kanban d'un projet | gestionnaire du projet, autres gestionnaires (lecture seule), admin |
| Consulter la fiche d'une tâche | en plus : le développeur affecté à cette tâche (affectation active) |
| Créer une tâche, changer un statut, affecter ou retirer un développeur | gestionnaire du projet, admin |
| Saisir et soumettre sa feuille de temps | développeur |
| Voir la liste des approbations | gestionnaires, admin (chacun ne voit que son périmètre) |
| Consulter le détail d'une feuille | gestionnaire du projet de la feuille, admin, employé à qui elle appartient |
| Approuver ou refuser une feuille | gestionnaire du projet de la feuille, admin |

- Visiteur non connecté : renvoyé vers `connexion`. Utilisateur sans le droit : page 403 avec un message.
- Règles écrites dans `projets/acces.py` et `temps/acces.py`.
- Dans un gabarit, les boutons de modification ne s'affichent que si `peut_modifier` (tâches) ou `peut_decider` (feuilles) est vrai.

## 2. Routes

| Nom | Adresse | Méthode | Gabarit | Vue |
|---|---|---|---|---|
| `tache_creer` | `/projets/<id_projet>/taches/creer/` (`?parent=<id_tache>` pour une sous-tâche) | GET, POST | `projets/tache_creer.html` | `projets/vues_taches.py` |
| `tache_detail` | `/projets/taches/<id_tache>/` | GET | `projets/tache_detail.html` | idem |
| `tache_affectations` | `/projets/taches/<id_tache>/affectations/` | GET, POST | `projets/tache_affectations.html` | idem |
| `tache_statut` | `/projets/taches/<id_tache>/statut/` | POST | — | idem |
| `projet_arborescence` | `/projets/<id_projet>/arborescence/` | GET | `projets/arborescence.html` | idem |
| `projet_kanban` | `/projets/<id_projet>/kanban/` | GET | `projets/kanban.html` | idem |
| `feuille_temps` | `/temps/feuille/` (renvoie vers la semaine en cours) | GET | — | `temps/vues_feuille.py` |
| `feuille_semaine` | `/temps/feuille/<année>/<semaine>/` | GET, POST | `temps/feuille.html` | idem |
| `feuille_soumettre` | `/temps/feuille/<année>/<semaine>/soumettre/` | POST | — | idem |
| `approbations` | `/temps/approbations/` | GET | `temps/approbations.html` | `temps/vues_approbation.py` |
| `feuille_detail` | `/temps/feuilles/<id_feuille>/` | GET | `temps/feuille_detail.html` | idem |
| `feuille_approuver` | `/temps/feuilles/<id_feuille>/approuver/` | POST | — | idem |
| `feuille_refuser` | `/temps/feuilles/<id_feuille>/refuser/` | POST | — | idem |

- Liens : `{% url 'tache_detail' tache.pk %}`, `{% url 'projet_kanban' projet.pk %}`, `{% url 'feuille_semaine' annee semaine %}`, `{% url 'feuille_detail' feuille.pk %}`, etc.
- Sous-tâche : `{% url 'tache_creer' projet.pk %}?parent={{ tache.pk }}`.
- Toute action (POST) passe par un formulaire avec `{% csrf_token %}`, jamais par un lien.
- Tant que le gabarit d'un écran n'existe pas, la vue affiche `templates/ecran_a_venir.html`. Dès que le gabarit est fusionné au nom indiqué, la vue l'utilise sans autre changement.

## 3. Statuts

| Objet | Code | Affiché |
|---|---|---|
| Tâche (`tache.statut_tache`) | `EN_ATTENTE`, `ACTIVE`, `EN_REVISION`, `TERMINEE` | `{{ tache.get_statut_tache_display }}` |
| Feuille (`feuille.statut`) | `BROUILLON`, `SOUMISE`, `APPROUVEE`, `REFUSEE` | `{{ feuille.get_statut_display }}` |

Une nouvelle tâche est `EN_ATTENTE` si aucun autre statut n'est choisi (US-14). Une tâche `TERMINEE` n'accepte plus d'heures (US-16). Une feuille `APPROUVEE` est verrouillée (US-44) ; une feuille `REFUSEE` redevient modifiable (US-43).

---

## 4. Données de chaque écran

### Nouvelle tâche — `tache_creer` (US-10, US-14)

| Variable | Contenu | Carte |
|---|---|---|
| `projet` | le projet | A1 |
| `parent` | la tâche parente, ou `None` pour une tâche de premier niveau | A1 |
| `form` | champs `nom_tache` (obligatoire), `description`, `heures_estimees` (0 ou plus), `date_echeance`, `statut_tache` (proposé : `EN_ATTENTE`) | A2 |

- Le formulaire est envoyé en POST à la même adresse (`action=""` garde le `?parent=`).
- Une parente d'un autre projet donne une page introuvable (404).
- Après l'enregistrement : redirection vers `tache_detail` de la nouvelle tâche, avec le message « Tâche « <nom> » créée. ».
- La tâche est créée par `creer_tache` (Y1) avec le statut choisi (paramètre `statut_tache`, `EN_ATTENTE` par défaut).
- Laissés vides, `heures_estimees` vaut 0 et `statut_tache` vaut `EN_ATTENTE`.

### Fiche d'une tâche — `tache_detail` (US-12, US-18, US-46)

| Variable | Contenu | Carte |
|---|---|---|
| `tache` | `nom_tache`, `description`, `statut_tache`, `heures_estimees`, `date_echeance`, `tache_parente` | A1 |
| `projet` | le projet de la tâche | A1 |
| `peut_modifier` | vrai pour le gestionnaire du projet et l'admin | A1 |
| `chemin` | les tâches parentes, de la plus haute à la parente directe (fil d'Ariane) | A2 |
| `sous_taches` | les sous-tâches directes | A2 |
| `affectations` | les affectations actives : `a.utilisateur`, `a.date_affectation` | A2 |
| `heures_saisies` | heures saisies sur cette tâche et toutes ses sous-tâches, chaque saisie comptée une fois (même total que l'arborescence) | A2 |
| `statuts` | liste `(code, libellé)` des quatre statuts, pour le changement de statut | A2 |

Boutons (si `peut_modifier`) : ajouter une sous-tâche, affecter (`tache_affectations`), changer le statut (formulaire POST vers `tache_statut`).

### Changer le statut — `tache_statut` (US-15), depuis la fiche ou le Kanban

- Formulaire POST, champs `statut` (un code de la section 3) et `next` (l'adresse où revenir, par exemple `{{ request.path }}`).
- Après : retour à `next` s'il s'agit d'une adresse du site, sinon à la fiche de la tâche. Message de confirmation.
- Le glisser-déposer du Kanban (SortableJS) envoie le même formulaire.

### Affectation des développeurs — `tache_affectations` (US-17, US-18)

| Variable | Contenu | Carte |
|---|---|---|
| `tache`, `projet` | la tâche et son projet | A1 |
| `affectations` | les affectations actives : `a.utilisateur`, `a.date_affectation` | A2 |
| `developpeurs_disponibles` | comptes actifs de rôle Développeur pas encore affectés à cette tâche, triés par nom | A2 |

- Formulaire POST à la même adresse, champs `action` (`affecter` ou `retirer`) et `utilisateur` (identifiant du compte).
- Retirer une affectation la désactive sans supprimer les heures déjà saisies.
- Une tâche `TERMINEE` ne reçoit plus de nouvelle affectation : `affecter` (Y1) refuse et la vue affiche son message.
- Après : retour sur la même page, avec un message.

### Arborescence — `projet_arborescence` (US-11, US-28)

| Variable | Contenu | Carte |
|---|---|---|
| `projet` | le projet (`projet.heures_estimees_totales` = budget) | A1 |
| `peut_modifier` | vrai pour le gestionnaire du projet et l'admin | A1 |
| `arbre` | liste des tâches de premier niveau ; chaque élément est un nœud | A2 |
| `total_saisi` | heures saisies sur tout le projet, chaque saisie comptée une fois | A2 |

Un nœud contient : `noeud.tache`, `noeud.niveau` (0 pour le premier niveau), `noeud.enfants` (liste de nœuds), `noeud.heures_estimees` (estimation de la tâche) et `noeud.heures_saisies` (heures de la tâche et de toutes ses sous-tâches, sans double comptage). L'affichage est récursif : un gabarit partiel s'inclut lui-même pour les enfants.

### Kanban — `projet_kanban` (US-25)

| Variable | Contenu | Carte |
|---|---|---|
| `projet` | le projet | A1 |
| `peut_modifier` | vrai pour le gestionnaire du projet et l'admin ; sinon tableau en lecture seule | A1 |
| `colonnes` | quatre colonnes dans l'ordre En attente, Active, En révision, Terminée : `colonne.code`, `colonne.libelle`, `colonne.taches` (triées par échéance, puis par nom) | A2 |

- Chaque tâche porte aussi `tache.heures_saisies` (heures saisies sur la tâche elle-même) et ses affectations préchargées : les filtres de `projets/templatetags/projet_vues.py` les reprennent sans relire la base.

### Feuille de temps — `feuille_semaine` (US-30 à 37, 43, 44)

| Variable | Contenu | Carte |
|---|---|---|
| `annee`, `semaine` | la semaine affichée (numéro ISO) | A1 |
| `jours` | les sept dates de la semaine, du lundi au dimanche | A1 |
| `semaine_precedente`, `semaine_suivante` | `{annee, semaine}` pour les flèches : `{% url 'feuille_semaine' semaine_precedente.annee semaine_precedente.semaine %}` | A1 |
| `lignes` | une ligne par tâche saisissable (affectée et non terminée, US-34) ou ayant déjà des heures cette semaine | A3 |
| `feuilles` | les feuilles de la semaine, une par projet : `feuille.projet`, `feuille.statut`, `feuille.commentaire_refus` (US-36) | A3 |
| `totaux_jours`, `total_semaine` | totaux de la grille | A3 |
| `peut_soumettre` | vrai s'il reste une feuille en Brouillon ou Refusée | A3 |
| `erreurs` | messages d'erreur de l'enregistrement (heures invalides, etc.) | A3 |

Une ligne contient : `ligne.tache`, `ligne.modifiable` (faux si la feuille du projet est soumise ou approuvée, si la tâche est terminée ou si l'affectation a été retirée ; la ligne reste affichée si elle a des heures cette semaine), `ligne.total` et `ligne.cases` (sept cases : `case.date`, `case.heures`, `case.note`, `case.champ_heures`, `case.champ_note`).

- Enregistrer : POST à la même adresse ; chaque case envoie `h-<id_tache>-<AAAA-MM-JJ>` (heures, vide = aucune saisie) et `n-<id_tache>-<AAAA-MM-JJ>` (note). Ce sont les valeurs de `case.champ_heures` et `case.champ_note`.
- Règles (Y2) : plus de 0 h et au plus 24 h par jour ; tâche affectée et non terminée.
- Si l'enregistrement échoue, rien n'est enregistré : la page réaffiche les valeurs tapées et le message dans `erreurs`. S'il réussit : retour à la même semaine, avec le message « Heures enregistrées. ».
- Soumettre : formulaire POST vers `feuille_soumettre`, sans champ. Le bouton soumet toutes les feuilles de la semaine encore en Brouillon ou Refusée (`soumettre_semaine`, Y2), puis revient à la semaine avec un message.

### Approbations — `approbations` (US-39)

| Variable | Contenu | Carte |
|---|---|---|
| `a_traiter` | feuilles soumises du périmètre, les plus anciennes d'abord | A3 |
| `traitees` | feuilles approuvées ou refusées du périmètre, les plus récentes d'abord | A3 |

Pour chaque feuille : `feuille.employe`, `feuille.projet`, `feuille.annee`, `feuille.semaine_numero`, `feuille.get_statut_display`, `feuille.date_soumission`, `feuille.total_heures`. Le périmètre est celui des projets du gestionnaire connecté ; l'admin voit tout.

### Détail d'une feuille — `feuille_detail` (US-40, US-42)

| Variable | Contenu | Carte |
|---|---|---|
| `feuille` | `employe`, `projet`, `annee`, `semaine_numero`, `statut`, `approbateur`, `date_soumission`, `date_decision`, `commentaire_refus` | A1 |
| `peut_decider` | vrai si la feuille est soumise et relève du périmètre de l'utilisateur | A1 |
| `saisies` | `s.date_saisie`, `s.tache`, `s.heures_travaillees`, `s.commentaire`, triées par date puis par tâche | A3 |
| `total_heures` | total de la feuille | A3 |

- Approuver : formulaire POST vers `feuille_approuver`, sans champ.
- Refuser : formulaire POST vers `feuille_refuser`, champ `motif` obligatoire.
- Après une décision : retour à `approbations`, avec un message. En cas d'erreur (motif vide, feuille déjà traitée) : retour au détail de la feuille, avec le message.

---

## 5. Navigation (`base.html`)

- Gestionnaire : l'onglet « Approbations » mène à `approbations`.
- Développeur : l'onglet « Feuille de temps » mène à `feuille_temps`.
- Tableau de bord (gabarit de Julien) : pour chaque projet, des liens vers `projet_arborescence`, `projet_kanban` et `tache_creer`.
- Mes tâches (gabarit de Julien) : chaque tâche mène à `tache_detail`.
