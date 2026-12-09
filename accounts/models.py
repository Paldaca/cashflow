from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class Profile(models.Model):
    ROLE_CHOICES = [
        ('Editor', 'Editor'),
        ('Viewer', 'Viewer'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    edit = models.CharField(
        max_length=10, 
        choices=ROLE_CHOICES, 
        default='Editor',
        verbose_name="Edit"
    )

    def __str__(self):
        return f"Perfil de {self.user.username} - {self.edit}"

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if not hasattr(instance, 'profile'):
        Profile.objects.create(user=instance)
    instance.profile.save()


class SystemUpdateNotice(models.Model):
    """Aviso global de actualización del sistema mostrado como toast tras iniciar sesión."""

    message = models.CharField(max_length=280, verbose_name="Mensaje")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="Activa")
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_update_notices',
        verbose_name="Publicado por",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de publicación")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Última actualización")

    class Meta:
        verbose_name = "Aviso de actualización"
        verbose_name_plural = "Avisos de actualización"
        ordering = ['-created_at', '-id']

    def __str__(self):
        estado = "Activa" if self.is_active else "Inactiva"
        return f"[{estado}] {self.message[:60]}"


class SystemUpdateDismissal(models.Model):
    """Registro de cierre por usuario para no repetir un aviso ya descartado."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='update_dismissals',
        verbose_name="Usuario",
    )
    notice = models.ForeignKey(
        SystemUpdateNotice,
        on_delete=models.CASCADE,
        related_name='dismissals',
        verbose_name="Aviso",
    )
    dismissed_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de cierre")

    class Meta:
        verbose_name = "Cierre de aviso de actualización"
        verbose_name_plural = "Cierres de avisos de actualización"
        unique_together = ('user', 'notice')

    def __str__(self):
        return f"{self.user.username} cerró aviso #{self.notice_id}"
