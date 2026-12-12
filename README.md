# Gestionnaire de temps et de projets - LAG Inc.

Projet de conception du cours **6GEI505 - Méthodes de gestion de projets informatiques**, UQAC, automne 2026.

## Présentation

Application web de gestion des projets, des tâches, des affectations et des feuilles de temps, réalisée avec **Python, Django et MySQL**.

L'application propose trois rôles :

- **Administrateur :** gestion des comptes, des droits d'accès et de l'ensemble des projets.
- **Gestionnaire :** gestion des projets, des tâches, des affectations, des modèles et approbation des feuilles de temps.
- **Développeur :** consultation des tâches affectées, saisie et soumission des feuilles de temps.

Ce guide présente les étapes nécessaires à l'installation et à l'utilisation de la version finale de l'application sous Windows 11.

Le code source et les migrations sont partagés sur GitHub. Les bases de données et les identifiants restent propres à chaque installation.

## 1. Prérequis

- **Windows 11**
- **Python 3.14.x** (`py -3.14 --version`)
- **MySQL Server 8.4 LTS**, démarré en tant que service Windows (généralement `MySQL84`)
- **MySQL Workbench** ou un client MySQL pour exécuter les commandes SQL
- **Git** et un accès au dépôt GitHub de l'équipe

**Dépendances Python :** elles sont définies dans `requirements.txt`, notamment Django 5.2, `mysqlclient` et `python-dotenv`. Il n'est pas nécessaire de les installer séparément.

**Déploiement :** la version livrée est destinée à une utilisation locale sous Windows 11 avec le serveur de développement Django. Aucun environnement Docker ni service d'hébergement externe n'est nécessaire.

## 2. Récupérer le dépôt

Dans l'invite de commandes (**CMD**) :

```cmd
git clone https://github.com/17Yannick17/Gestionnaire-de-temps-et-de-projets-LAG-Inc.git
cd Gestionnaire-de-temps-et-de-projets-LAG-Inc
```

Si le dépôt est déjà présent, récupérez les derniers changements **fusionnés** sur la branche de travail prévue par l'équipe :

```cmd
git pull
```

## 3. Créer l'environnement virtuel et installer les dépendances

Depuis le dossier contenant `manage.py` et `requirements.txt` :

```cmd
py -3.14 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

L'invite de commandes doit commencer par `(.venv)` après l'activation.

Pour activer l'environnement depuis **PowerShell** (si la politique d'exécution le permet) :

```powershell
.\.venv\Scripts\Activate.ps1
```

Pour vérifier les versions installées :

```cmd
python --version
python -m django --version
python -m pip check
```

> Si `python` n'est pas reconnu en dehors de l'environnement virtuel, utiliser `py -3.14` pour créer celui-ci. Une fois `.venv` activé, la commande `python` doit fonctionner.

## 4. Démarrer MySQL et créer la base locale

Vérifier l'état du service MySQL dans CMD :

```cmd
sc query MySQL84
```

L'état attendu est `STATE : 4 RUNNING`. Si le service porte un autre nom, utiliser ce nom. S'il est arrêté, le démarrer depuis **Services Windows** ou avec les droits d'administrateur.

Ouvrir **MySQL Workbench**, se connecter à son **propre serveur local** avec le compte `root`, puis exécuter :

```sql
CREATE DATABASE IF NOT EXISTS lag_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER 'lag_app'@'localhost'
    IDENTIFIED BY 'REMPLACER_PAR_UN_MOT_DE_PASSE_FORT';

GRANT ALL PRIVILEGES ON lag_db.*
    TO 'lag_app'@'localhost';
```

- Remplacer le mot de passe d'exemple par un mot de passe personnel.

Vérifier dans Workbench :

```sql
SHOW DATABASES;
SHOW GRANTS FOR 'lag_app'@'localhost';
```

Chaque membre crée sa base **sur son ordinateur**. Les données de ces bases ne sont pas synchronisées automatiquement par GitHub.

## 5. Configurer le fichier `.env`

Depuis le dossier du projet, créer le fichier local à partir de l'exemple, si celui-ci existe :

```cmd
copy .env.example .env
```

Vérifier toutes les valeurs du fichier `.env`, même si `.env.example` contient des paramètres préremplis. La configuration locale attendue est :

```dotenv
SECRET_KEY="VOTRE_CLE_DJANGO_GENEREE"
DEBUG=True
DB_NAME=lag_db
DB_USER=lag_app
DB_PASSWORD="VOTRE_MOT_DE_PASSE_MYSQL"
DB_HOST=localhost
DB_PORT=3306
```

Générer une clé Django personnelle depuis l'environnement virtuel :

```cmd
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copier la clé produite dans `SECRET_KEY` sans l'envoyer à d'autres personnes. `DB_PASSWORD` est celui de **votre propre utilisateur `lag_app`**, pas nécessairement celui de `root`.

Le fichier `config/settings.py` charge `.env` avec `python-dotenv`. **Ne jamais publier `.env` ni les identifiants dans GitHub.** Vérifier que `.gitignore` contient au minimum :

```gitignore
.venv/
.env
__pycache__/
*.pyc
```

## 6. Vérifier Django et appliquer les migrations

D'abord, contrôler la configuration :

```cmd
python manage.py check
```

Le projet utilise un modèle utilisateur personnalisé :

```python
AUTH_USER_MODEL = 'comptes.Utilisateur'
```

Vérifier les migrations reçues depuis GitHub et examiner les opérations prévues :

```cmd
python manage.py showmigrations comptes projets temps
python manage.py migrate --plan
```

Lorsque les migrations du projet ont été revues et sont présentes dans le dépôt, les appliquer à la base **locale** :

```cmd
python manage.py migrate
```

Créer le compte administrateur initial avec : 
```cmd
python manage.py createsuperuser
```

> Les équipiers n'ont normalement **pas besoin d'exécuter `makemigrations`** après avoir cloné le projet : ils appliquent les migrations déjà versionnées. `makemigrations` sert lorsqu'un membre modifie volontairement les modèles et prépare une nouvelle migration à faire réviser.

## 7. Tester la connexion Django-MySQL

Exécuter cette commande depuis le dossier du projet, avec `.venv` activé :

```cmd
python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print('Base :', connection.settings_dict['NAME']); print('Connexion :', connection.is_usable())"
```

Résultat attendu :

```text
Base : lag_db
Connexion : True
```

Pour vérifier que les tables métier existent, exécuter dans MySQL Workbench :

```sql
USE lag_db;
SHOW TABLES;
```

Les **sept tables métier** prévues dans la version actuelle du modèle sont :

- `ROLE` et `UTILISATEUR` ;
- `PROJET`, `TACHE` et `AFFECTATION` ;
- `FEUILLE_TEMPS` et `SAISIE_TEMPS`.

`MEMBRE_PROJET` a été retirée du modèle. Les membres d'un projet sont déduits des affectations à ses tâches. MySQL peut afficher les noms des tables en minuscules sous Windows. Django crée aussi ses propres tables techniques (`django_migrations`, sessions, permissions, etc.).

## 8. Lancer l'application

```cmd
python manage.py runserver
```

Ouvrir **http://127.0.0.1:8000/** dans Google Chrome.

La page d'accueil permet de se connecter ou de demander la création d'un compte. Toute nouvelle demande doit être approuvée par un administrateur.

Le serveur Django est destiné à l'utilisation locale et à la démonstration, et non à la mise en production.

Arrêter le serveur avec `Ctrl + C`.

## 9. Données de démonstration

Le chargement des données de démonstration est facultatif.

Créer au moins un compte Gestionnaire et un compte Développeur, puis approuver ces comptes avec l'administrateur.

Dans un second terminal, avec l'environnement virtuel activé, exécuter :

```cmd
python manage.py peupler_demo_s4
```

## 10. Tests automatisés

Pour exécuter les tests de l'application :

```cmd
python manage.py test
```

Django utilise une base de données temporaire pour les tests. Pour la configuration MySQL proposée dans ce guide, le compte `lag_app` doit également disposer des droits nécessaires sur la base `test_lag_db`.

Exécuter avec le compte root dans MySQL Workbench, si nécessaire :

```sql
GRANT ALL PRIVILEGES ON test_lag_db.* TO 'lag_app'@'localhost';
```

Bilan de la validation finale :

- 372 tests automatisés réussis.
- 69 exigences fonctionnelles.
- 21 exigences non fonctionnelles.

## 11. Tests de performance

Les tests de performance ont été réalisés avec Playwright et Google Chrome sur une base contenant initialement 10 000 saisies de temps.

- 35 mesures effectuées.
- 35 mesures conformes.
- Temps maximal observé : 0,910 seconde.
- Seuil maximal admissible : 2 secondes.
- Six exigences de performance validées dans les conditions testées, sans charge concurrente.

Les fichiers de validation sont disponibles aux emplacements suivants :

- `performance_lag.py`
- `docs/validation/bilan_performance.csv`
- `docs/validation/resultats_performance.csv`

Playwright est une dépendance facultative, nécessaire uniquement pour reproduire les essais de performance.

Après son installation dans un environnement Python compatible contenant également les dépendances du projet, exécuter :

```cmd
python manage.py test performance_lag
```

## 12. Documentation utilisateur

Le [manuel d'utilisation](docs/Manuel_utilisation_LAG_Inc.pdf) présente les fonctionnalités de l'application, les procédures propres aux trois rôles, les messages d'erreur courants et les instructions d'installation locale.


## 13. Équipe de développement

- Yannick Hien
- Julien Zongo
- Razack Zongo

Université du Québec à Chicoutimi (UQAC).
Automne 2026.