"""Configuración del servidor público de Arena Burger."""
from .settings import *  # noqa: F403

DEBUG = False

if not os.getenv('DJANGO_ALLOWED_HOSTS', '').strip() or not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured('Definí los hosts públicos en DJANGO_ALLOWED_HOSTS.')

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True

if MP_ENABLED and MP_ENVIRONMENT != 'production':
    raise ImproperlyConfigured('El servidor público requiere MP_ENVIRONMENT=production para habilitar cobros.')
