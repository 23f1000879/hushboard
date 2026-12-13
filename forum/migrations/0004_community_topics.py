from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def seed_topics(apps, schema_editor):
    Topic = apps.get_model("forum", "Topic")
    Thread = apps.get_model("forum", "Thread")
    alias = schema_editor.connection.alias
    topics = Topic.objects.using(alias)
    threads = Thread.objects.using(alias)
    for slug, name in (("life", "Life"), ("work", "Work"), ("tech", "Tech")):
        topics.get_or_create(slug=slug, defaults={"name": name})
    for slug in threads.exclude(topic="").values_list("topic", flat=True).distinct():
        topics.get_or_create(slug=slug, defaults={"name": slug.capitalize()})
    threads.filter(topic="").update(topic=None)


def restore_empty_topics(apps, schema_editor):
    Thread = apps.get_model("forum", "Thread")
    Thread.objects.using(schema_editor.connection.alias).filter(topic__isnull=True).update(topic="")


class Migration(migrations.Migration):
    dependencies = [
        ("forum", "0003_reply_visible_thread_visible_contentflag"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Topic",
            fields=[
                ("slug", models.SlugField(allow_unicode=True, max_length=48, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=48)),
                ("created_by", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["name", "slug"]},
        ),
        migrations.AlterField(
            model_name="thread", name="topic",
            field=models.CharField(blank=True, db_index=True, max_length=16, null=True),
        ),
        migrations.RunPython(seed_topics, restore_empty_topics),
        migrations.AlterField(
            model_name="thread", name="topic",
            field=models.ForeignKey(
                blank=True, db_column="topic", null=True, on_delete=django.db.models.deletion.PROTECT,
                to="forum.topic",
            ),
        ),
    ]
