"""
Configuracion de Django para Red Goat Eyes.
Todo lo sensible sale de variables de entorno (.env); nada se escribe aqui.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _booleano(nombre, defecto="False"):
    return os.getenv(nombre, defecto).strip().lower() in ("1", "true", "si", "yes", "on")


# ---------------- Seguridad ----------------
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = _booleano("DJANGO_DEBUG")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")


# ---------------- Aplicaciones ----------------
# Sin admin, auth ni contenttypes: la base la crean tus scripts SQL,
# asi Django no necesita migraciones ni permiso para crear tablas.
INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "nucleo",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "api.errores.ErroresApiMiddleware",
]


ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"


# ---------------- Plantillas ----------------
# Jinja2 como motor. autoescape viene activado: todo {{ valor }} se escapa
# solo, igual que tu textContent en JavaScript (protege de XSS).
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.jinja2.Jinja2",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "environment": "config.jinja2.environment",
        },
    },
]


# ---------------- Base de datos ----------------
# Dos conexiones con roles distintos, igual que en Flask:
#   default -> rge_flask (tienda)     panel -> rge_panel (reportes)
def _conexion(usuario, variable_clave):
    return {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": usuario,
        "PASSWORD": os.environ[variable_clave],
        "CONN_MAX_AGE": 60,
    }


DATABASES = {
    "default": _conexion("rge_flask", "RGE_FLASK_PASSWORD"),
    "panel": _conexion("rge_panel", "RGE_PANEL_PASSWORD"),
}


# ---------------- Sesion ----------------
# La sesion va firmada dentro de la cookie: no necesita tabla en la base
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "api.errores.csrf_fallido"


# ---------------- Idioma y hora ----------------
# USE_TZ = False porque tus columnas son TIMESTAMP sin zona, en hora de Quito.
# Con True, Django pondria la conexion en UTC y las fechas quedarian 5 horas adelantadas.
LANGUAGE_CODE = "es"
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = False

# ---------------- Archivos estaticos (CSS, JS, imagenes) ----------------
# Viven en web/static/. Con DEBUG=True, runserver los sirve solo.
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]


# ---------------- Fotos subidas desde el panel ----------------
# Viven en web/media/ (fuera de Git) y se ven en /media/...
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# ---------------- Registro (logs) ----------------
# Muestra en "docker compose logs web" los avisos del nucleo y de la API,
# con el mismo formato que usaba Flask
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
            "datefmt": "%H:%M:%S",
        },
    },
    "handlers": {
        "consola": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "loggers": {
        "nucleo": {"handlers": ["consola"], "level": "INFO"},
        "api": {"handlers": ["consola"], "level": "INFO"},
    },
}
