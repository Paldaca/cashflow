import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _use_sqlite(env=None) -> bool:
    source = os.environ if env is None else env
    return source.get('DJANGO_USE_SQLITE', '').lower() in ('1', 'true', 'yes')


def get_database_config(env=None, base_dir=BASE_DIR) -> dict:
    """Construye la configuración DATABASES sin credenciales literales de respaldo."""
    source = os.environ if env is None else env
    if _use_sqlite(source):
        return {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': base_dir / source.get('SQLITE_DB_NAME', 'test_db.sqlite3'),
                'TEST': {
                    'NAME': ':memory:',
                },
            }
        }
    return {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': source.get('DB_NAME', 'cashflow_db'),
            'USER': source.get('DB_USER', ''),
            'PASSWORD': source.get('DB_PASSWORD', ''),
            'HOST': source.get('DB_HOST', 'localhost'),
            'PORT': source.get('DB_PORT', '3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
            },
        }
    }


DATABASES = get_database_config()
