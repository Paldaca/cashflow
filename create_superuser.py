# create_superuser.py
import os
import sys
import django


def crear_superusuario_desde_entorno(env=None):
    """Crea un superusuario leyendo DJANGO_SUPERUSER_* desde variables de entorno."""
    source = os.environ if env is None else env
    username = (source.get('DJANGO_SUPERUSER_USERNAME') or '').strip()
    email = (source.get('DJANGO_SUPERUSER_EMAIL') or '').strip()
    password = source.get('DJANGO_SUPERUSER_PASSWORD') or ''

    faltantes = [
        nombre for nombre, valor in (
            ('DJANGO_SUPERUSER_USERNAME', username),
            ('DJANGO_SUPERUSER_EMAIL', email),
            ('DJANGO_SUPERUSER_PASSWORD', password),
        ) if not valor
    ]
    if faltantes:
        raise RuntimeError(
            "Faltan variables de entorno requeridas para crear el superusuario: "
            + ", ".join(faltantes)
        )

    from django.contrib.auth import get_user_model
    User = get_user_model()

    if not User.objects.filter(username=username).exists():
        User.objects.create_superuser(username=username, email=email, password=password)
        print(f'Superusuario "{username}" creado exitosamente.')
        return True
    print(f'El usuario "{username}" ya existe.')
    return False


if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'CashFlow.settings')
    django.setup()
    try:
        crear_superusuario_desde_entorno()
    except RuntimeError as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)
