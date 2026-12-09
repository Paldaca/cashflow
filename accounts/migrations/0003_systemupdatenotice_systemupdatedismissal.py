from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('accounts', '0002_alter_profile_id'),
    ]

    operations = [
        migrations.CreateModel(
            name='SystemUpdateNotice',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('message', models.CharField(max_length=280, verbose_name='Mensaje')),
                ('is_active', models.BooleanField(db_index=True, default=True, verbose_name='Activa')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Fecha de publicación')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Última actualización')),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_update_notices', to=settings.AUTH_USER_MODEL, verbose_name='Publicado por')),
            ],
            options={
                'verbose_name': 'Aviso de actualización',
                'verbose_name_plural': 'Avisos de actualización',
                'ordering': ['-created_at', '-id'],
            },
        ),
        migrations.CreateModel(
            name='SystemUpdateDismissal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('dismissed_at', models.DateTimeField(auto_now_add=True, verbose_name='Fecha de cierre')),
                ('notice', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='dismissals', to='accounts.systemupdatenotice', verbose_name='Aviso')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='update_dismissals', to=settings.AUTH_USER_MODEL, verbose_name='Usuario')),
            ],
            options={
                'verbose_name': 'Cierre de aviso de actualización',
                'verbose_name_plural': 'Cierres de avisos de actualización',
                'unique_together': {('user', 'notice')},
            },
        ),
    ]
