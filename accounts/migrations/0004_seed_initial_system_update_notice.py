from django.db import migrations


INITIAL_UPDATE_MESSAGE = "Novedad: Implementadas mejoras de estabilidad en CashFlow :)"


def seed_initial_update_notice(apps, schema_editor):
    SystemUpdateNotice = apps.get_model('accounts', 'SystemUpdateNotice')
    if not SystemUpdateNotice.objects.exists():
        SystemUpdateNotice.objects.create(
            message=INITIAL_UPDATE_MESSAGE,
            is_active=True,
        )


def unseed_initial_update_notice(apps, schema_editor):
    SystemUpdateNotice = apps.get_model('accounts', 'SystemUpdateNotice')
    SystemUpdateNotice.objects.filter(message=INITIAL_UPDATE_MESSAGE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0003_systemupdatenotice_systemupdatedismissal'),
    ]

    operations = [
        migrations.RunPython(seed_initial_update_notice, unseed_initial_update_notice),
    ]
