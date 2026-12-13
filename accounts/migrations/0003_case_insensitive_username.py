from django.db import migrations
from django.db.models import Count
from django.db.models.functions import Lower


def check_usernames(apps, schema_editor):
    User = apps.get_model("auth", "User")
    users = User.objects.using(schema_editor.connection.alias)
    if users.annotate(folded=Lower("username")).values("folded").annotate(
        count=Count("pk")
    ).filter(count__gt=1).exists():
        raise RuntimeError(
            "Existing usernames differ only by case. Resolve the conflicting names before migrating."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_requestlimit"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(check_usernames, migrations.RunPython.noop),
        migrations.RunSQL(
            "CREATE UNIQUE INDEX auth_user_username_lower_unique ON auth_user (LOWER(username))",
            "DROP INDEX auth_user_username_lower_unique",
        ),
    ]
