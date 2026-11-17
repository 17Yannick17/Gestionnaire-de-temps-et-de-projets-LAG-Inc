
from django.db import migrations


def initialiser_roles(apps, schema_editor):
    Role = apps.get_model("comptes", "Role")
    db_alias = schema_editor.connection.alias

    roles = [
        ("ADMIN", "Administrateur système"),
        ("GESTIONNAIRE", "Gestionnaire"),
        ("DEVELOPPEUR", "Développeur"),
    ]

    for code, description in roles:
        Role.objects.using(db_alias).get_or_create(
            code_role=code,
            defaults={"description": description},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("comptes", "0003_utilisateur_statut_demande"),
    ]

    operations = [
        migrations.RunPython(
            initialiser_roles,
            migrations.RunPython.noop,
        ),
    ]
