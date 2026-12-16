FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Junta el CSS, el JS y las imagenes en /app/staticfiles, de donde los sirve
# WhiteNoise. settings.py exige estas variables y aqui todavia no hay .env:
# se pasan valores de mentira solo para este paso (no quedan en la imagen).
RUN DJANGO_SECRET_KEY=solo-para-collectstatic POSTGRES_DB=x \
    RGE_FLASK_PASSWORD=x RGE_PANEL_PASSWORD=x \
    python manage.py collectstatic --noinput

# La tienda no corre como root: si alguien lograra entrar por un fallo de
# la aplicacion, no tendria permisos de administrador dentro del contenedor
RUN useradd --create-home tienda
USER tienda

EXPOSE 8005

# Produccion: gunicorn con 3 procesos. --access-logfile - muestra cada visita
# en "docker compose logs web". En desarrollo, compose.override.yaml cambia
# este comando por runserver.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8005", \
     "--workers", "3", "--timeout", "60", "--access-logfile", "-"]
