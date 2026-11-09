# Gestionnaire de temps et de projets - LAG Inc.

Projet de conception 6GEI505 (UQAC, automne 2026).

## Prérequis

- Windows 11
- Python 3.12, 3.13 ou 3.14 (testé avec 3.14.2)
- MySQL 8.4 LTS (testé avec 8.4.13)
- Git

## Installation

1. Cloner le dépôt :

   ```
   git clone https://github.com/17Yannick17/Gestionnaire-de-temps-et-de-projets-LAG-Inc.git
   cd Gestionnaire-de-temps-et-de-projets-LAG-Inc
   ```

2. Créer et activer l'environnement virtuel :

   ```
   python -m venv venv
   venv\Scripts\activate
   ```

3. Installer les dépendances :

   ```
   pip install -r requirements.txt
   ```

4. Créer la base de données, dans le client MySQL, avec le compte `root`.
   Choisissez votre propre mot de passe pour `lag_user` :

   ```sql
   CREATE DATABASE lag_inc CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'lag_user'@'localhost' IDENTIFIED BY 'choisir_un_mot_de_passe';
   GRANT ALL PRIVILEGES ON lag_inc.* TO 'lag_user'@'localhost';
   GRANT ALL PRIVILEGES ON test_lag_inc.* TO 'lag_user'@'localhost';
   ```

5. Copier `.env.example` vers `.env` :

   ```
   copy .env.example .env
   ```

   Dans `.env`, seules deux valeurs sont à remplir :

   - `SECRET_KEY` : générez votre clé avec la commande ci-dessous et collez-la entre les apostrophes ;
   - `DB_PASSWORD` : le mot de passe choisi pour `lag_user` à l'étape 4.

   ```
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Ne partagez jamais votre fichier `.env` : il est ignoré par Git.

6. Vérifier la configuration :

   ```
   python manage.py check
   ```

> Ne lancez pas `python manage.py migrate` avant que le modèle Utilisateur
> (carte Y1) soit fusionné dans `main`.

## Lancer le serveur

```
python manage.py runserver
```

Puis ouvrir http://127.0.0.1:8000

## Structure

- `config/` : réglages du projet
- `comptes/` : sécurité, authentification, rôles
- `projets/` : projets, tâches, affectations
- `temps/` : saisies, feuilles de temps
- `templates/` et `static/` : gabarits et fichiers statiques
