"""
Configuracion de Django para Red Goat Eyes.
Todo lo sensible sale de variables de entorno (.env); nada se escribe aqui.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _booleano(nombre, defecto="False"):
    return os.getenv(nombre, defecto).strip().lower() in ("1", "true", "si", "yes", "on")


# "localhost, 127.0.0.1" -> ["localhost", "127.0.0.1"]; vacio -> []
def _lista(nombre, defecto=""):
    return [valor.strip() for valor in os.getenv(nombre, defecto).split(",") if valor.strip()]


# ---------------- Seguridad ----------------
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

# DEBUG lo decide el compose: True en desarrollo (compose.override.yaml) y
# False en produccion (compose.yaml solo). Si no llega, queda en False.
DEBUG = _booleano("DJANGO_DEBUG")
ALLOWED_HOSTS = _lista("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# HTTPS va aparte de DEBUG: solo es True cuando la tienda esta detras de un
# certificado (un dominio real). Con True las cookies solo viajan cifradas;
# en http://localhost o desde el celular por tu red, el login dejaria de andar.
HTTPS = _booleano("DJANGO_HTTPS")
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
CSRF_TRUSTED_ORIGINS = _lista("DJANGO_CSRF_TRUSTED_ORIGINS")   # https://tudominio.com

if HTTPS:
    # El certificado lo pone un proxy delante (Cloudflare, nginx...): este
    # avisa con X-Forwarded-Proto que la visita llego por https
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30                    # 30 dias
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # La "lista de precarga" de los navegadores es casi permanente: si un dia
    # quitas HTTPS, tu dominio no abriria por meses. Se deja apagada a proposito
    SILENCED_SYSTEM_CHECKS = ["security.W021"]
else:
    # Estos 4 avisos de "check --deploy" piden HTTPS: no aplican en http://
    # (HSTS, redirigir a https y las dos cookies solo cifradas)
    SILENCED_SYSTEM_CHECKS = ["security.W004", "security.W008",
                              "security.W011", "security.W016"]


# ---------------- Aplicaciones ----------------
# Sin admin, auth ni contenttypes: la base la crean tus scripts SQL,
# asi Django no necesita migraciones ni permiso para crear tablas.
INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "nucleo",
]

# WhiteNoise va justo despues de SecurityMiddleware: entrega el CSS, el JS
# y las imagenes sin pasar por el resto de la aplicacion
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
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
# Con DEBUG=False, Django usa templates/404.html y templates/500.html.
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
# En produccion la conexion se reutiliza 60 s; antes de usarla se comprueba
# que siga viva (por ejemplo, despues de reiniciar la base o de restaurar un
# respaldo). En desarrollo se cierra al terminar cada peticion: runserver usa
# un hilo por cada conexion del navegador, y cada hilo se quedaria con la suya
# hasta pasar el limite de 5 conexiones de rge_panel.
def _conexion(usuario, variable_clave):
    return {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": usuario,
        "PASSWORD": os.environ[variable_clave],
        "CONN_MAX_AGE": 0 if DEBUG else 60,
        "CONN_HEALTH_CHECKS": True,
    }


DATABASES = {
    "default": _conexion("rge_flask", "RGE_FLASK_PASSWORD"),
    "panel": _conexion("rge_panel", "RGE_PANEL_PASSWORD"),
}


# ---------------- Sesion ----------------
# La sesion va firmada dentro de la cookie: no necesita tabla en la base.
# Si la cookie es solo HTTPS lo decide HTTPS (arriba), no DEBUG.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "api.errores.csrf_fallido"


# ---------------- Idioma y hora ----------------
# USE_TZ = False porque tus columnas son TIMESTAMP sin zona, en hora de Quito.
# Con True, Django pondria la conexion en UTC y las fechas quedarian 5 horas adelantadas.
LANGUAGE_CODE = "es"
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = False


# ---------------- Archivos estaticos (CSS, JS, imagenes) ----------------
# Viven en web/static/. En desarrollo los sirve runserver; en produccion,
# WhiteNoise los sirve comprimidos desde web/staticfiles/, la carpeta que
# arma "collectstatic" dentro de la imagen (ver el Dockerfile).
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}


# ---------------- Fotos subidas desde el panel ----------------
# Viven en web/media/ (fuera de Git) y se ven en /media/...
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# ---------------- Registro (logs) ----------------
# Muestra en "docker compose logs web" los avisos del nucleo, de la API
# y los de Django. Sin la linea "django", con DEBUG=False un error 500 no
# dejaria ningun rastro en los logs. En desarrollo tambien muestra los
# avisos informativos, como "views.py changed, reloading."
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
        "django": {"handlers": ["consola"], "level": "INFO" if DEBUG else "WARNING"},
        "nucleo": {"handlers": ["consola"], "level": "INFO"},
        "api": {"handlers": ["consola"], "level": "INFO"},
    },
}