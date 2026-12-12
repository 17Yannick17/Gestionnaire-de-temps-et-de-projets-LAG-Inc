"""Données fictives du manuel LAG Inc. — à lancer depuis la racine du projet.
Ne remplace ni ne supprime aucune donnée existante. Usage local uniquement.
"""
import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path


def main():
    if not Path(__file__).with_name('manage.py').is_file():
        raise SystemExit('Placez ce fichier à côté de manage.py.')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    django.setup()
    from django.conf import settings
    from django.db import transaction
    from django.utils import timezone
    from comptes.models import Role, Utilisateur
    from projets.models import Projet, Tache
    from projets.services import creer_tache, affecter, changer_statut
    from projets.modeles import enregistrer_comme_modele
    from temps.services import enregistrer_saisies, soumettre_semaine, approuver

    db = settings.DATABASES['default']
    if not settings.DEBUG or db.get('HOST', '') not in ('', 'localhost', '127.0.0.1', '::1'):
        raise SystemExit('Abandon : ce script est réservé à une base locale avec DEBUG=True.')

    comptes = [
        ('demo.manuel.gest@lag.example', 'Camille', 'Martin', Role.Code.GESTIONNAIRE),
        ('demo.manuel.autre@lag.example', 'Alex', 'Bernard', Role.Code.GESTIONNAIRE),
        ('demo.manuel.dev1@lag.example', 'Sofia', 'Dubois', Role.Code.DEVELOPPEUR),
        ('demo.manuel.dev2@lag.example', 'Thomas', 'Roy', Role.Code.DEVELOPPEUR),
    ]
    codes = ['MANUEL-WEB', 'MANUEL-AUTRE', 'MANUEL-MOD-WEB']
    today = timezone.localdate()
    lundi = today - timedelta(days=today.weekday())
    annee, semaine, _ = lundi.isocalendar()
    mot_de_passe = 'Demo!9-' + secrets.token_urlsafe(12)

    with transaction.atomic():
        if any(Utilisateur.objects.filter(email__iexact=c[0]).exists() for c in comptes) or any(
            Projet.objects.filter(code_projet__iexact=code).exists() for code in codes
        ):
            raise SystemExit('Données MANUEL déjà présentes ou code utilisé. Aucun changement effectué. Ne relancez pas la création.')
        roles = {}
        for code in (Role.Code.GESTIONNAIRE, Role.Code.DEVELOPPEUR):
            role = Role.objects.filter(code_role=code).first()
            if role is None:
                raise SystemExit('Rôles manquants : exécutez python manage.py migrate avant ce script.')
            roles[code] = role
        users = []
        for email, prenom, nom, code in comptes:
            users.append(Utilisateur.objects.create_user(
                email=email, password=mot_de_passe, first_name=prenom, last_name=nom,
                role=roles[code], is_active=True,
                statut_demande=Utilisateur.StatutDemande.APPROUVEE,
            ))
        gest, autre, dev1, dev2 = users

        def projet(code, titre, description, responsable, budget):
            p = Projet(code_projet=code, titre=titre, description=description,
                       gestionnaire=responsable, heures_estimees_totales=budget,
                       date_debut=lundi - timedelta(days=7),
                       date_echeance=lundi + timedelta(days=14), statut=Projet.Statut.ACTIF)
            p.full_clean()
            p.save()
            return p

        p = projet(codes[0], 'Développement d’une application Web',
                   'Conception et développement d’une application de gestion.', gest, 20)
        p2 = projet(codes[1], 'Maintenance du portail',
                    'Mise à jour du portail interne.', autre, 12)

        def tache(p, nom, desc, heures, statut, jours, parent=None):
            return creer_tache(acteur=p.gestionnaire, projet=p, nom_tache=nom,
                               description=desc, heures_estimees=heures, parent=parent,
                               statut_tache=statut, date_echeance=lundi + timedelta(days=jours))

        lot = tache(p, 'Développement de l’interface', 'Réaliser les écrans.', 8, Tache.Statut.ACTIVE, 7)
        formulaires = tache(p, 'Créer les formulaires', 'Créer les écrans de saisie.', 2, Tache.Statut.ACTIVE, 5, lot)
        donnees = tache(p, 'Vérifier les données', 'Valider les données saisies.', 5, Tache.Statut.EN_REVISION, 9, lot)
        tests = tache(p, 'Préparer les tests', 'Préparer les scénarios de validation.', 4, Tache.Statut.EN_ATTENTE, 12)
        analyse = tache(p, 'Analyser les besoins', 'Recenser les besoins fonctionnels.', 3, Tache.Statut.ACTIVE, 2)
        tache(p2, 'Mettre à jour la documentation', 'Actualiser les pages du portail.', 4, Tache.Statut.EN_ATTENTE, 8)

        for task, dev in [(formulaires, dev1), (donnees, dev1), (analyse, dev2)]:
            affecter(acteur=gest, tache=task, developpeur=dev)

        enregistrer_saisies(employe=dev1, annee=annee, semaine=semaine, saisies=[
            {'tache': formulaires, 'date': lundi, 'heures': '3.5', 'note': 'Création des formulaires de saisie.'},
            {'tache': donnees, 'date': lundi, 'heures': '2', 'note': 'Vérification des données.'},
        ])
        soumettre_semaine(employe=dev1, annee=annee, semaine=semaine)
        enregistrer_saisies(employe=dev2, annee=annee, semaine=semaine, saisies=[
            {'tache': analyse, 'date': lundi, 'heures': '2.5', 'note': 'Analyse des besoins et synthèse.'},
        ])
        feuilles = soumettre_semaine(employe=dev2, annee=annee, semaine=semaine)
        approuver(acteur=gest, feuille=feuilles[0])
        changer_statut(acteur=gest, tache=analyse, nouveau_statut=Tache.Statut.TERMINEE)
        enregistrer_comme_modele(acteur=gest, projet=p, code_projet=codes[2], titre='Application Web')

    print('\nDonnées de démonstration créées avec succès !')
    print(f'Semaine ISO : {annee}-{semaine:02d}')
    print('Projet principal : MANUEL-WEB | Modèle : MANUEL-MOD-WEB')
    print('Feuilles : Sofia (soumise), Thomas (approuvée).')
    print('\nConnectez-vous pour les captures :')
    print('Gestionnaire : ' + comptes[0][0])
    print('Mot de passe de démonstration : ' + mot_de_passe)
    print('Ce mot de passe est commun aux quatre nouveaux comptes fictifs :')
    for email, *_ in comptes[1:]:
        print('  ' + email)
    print('Conservez-le temporairement hors du dépôt Git. Ne le montrez pas dans les captures.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Création interrompue (transaction annulée si non validée) : {exc}', file=sys.stderr)
        sys.exit(1)
