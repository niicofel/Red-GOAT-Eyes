# ============================================================
# COMANDO ENVIAR_CORREOS
# Manda los recibos que quedaron en la cola (tabla envio_correo).
# Antes: backend/enviar_correos.py
#
#   Una sola vez:  python manage.py enviar_correos
#   Sin parar:     python manage.py enviar_correos --cada 60
#
# El servicio "correos" del compose.yaml lo usa sin parar: si Gmail
# fallo cuando se hizo la compra, aqui se vuelve a intentar (hasta 5).
# ============================================================
import signal
import threading

from django.core.management.base import BaseCommand
from django.db import connections

from nucleo.config import Config
from nucleo.services import CorreoService


class Command(BaseCommand):
    help = "Envia los recibos pendientes de la cola de correos"

    def add_arguments(self, parser):
        parser.add_argument("--cada", type=int, default=0,
                            help="Segundos entre revisiones. Sin esto, revisa una sola vez")
        parser.add_argument("--limite", type=int, default=20,
                            help="Cuantos correos manda como maximo en cada revision")


# ---------------- Punto de entrada ----------------
    def handle(self, *args, cada, limite, **opciones):
        servicio = CorreoService()

        if not servicio.configurado:
            self.stderr.write("SMTP sin configurar: falta SMTP_USUARIO o SMTP_CLAVE en el .env")
            return

        if cada <= 0:
            self._mostrar(servicio.enviar_pendientes(limite), siempre=True)
            return

        self._sin_parar(servicio, cada, limite)


# ---------------- Revisar la cola cada cierto tiempo ----------------
# docker compose stop manda la senal SIGTERM: se termina la vuelta
# actual y se sale, sin cortar un correo a medias
    def _sin_parar(self, servicio, cada, limite):
        detener = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: detener.set())
        signal.signal(signal.SIGINT, lambda *_: detener.set())

        self.stdout.write(f"Revisando la cola de correos cada {cada} s "
                          f"({Config.SMTP_HOST}:{Config.SMTP_PUERTO})")

        while not detener.is_set():
            try:
                self._mostrar(servicio.enviar_pendientes(limite))
            except Exception as error:  # un fallo raro no debe apagar el trabajador
                self.stderr.write(f"Error inesperado revisando la cola: {error}")
            finally:
                connections.close_all()  # la siguiente vuelta abre una conexion nueva
            detener.wait(cada)

        self.stdout.write("Trabajador de correos detenido")


# ---------------- Mostrar el resultado ----------------
# Sin parar, solo escribe cuando hubo algo que contar
    def _mostrar(self, resumen, siempre=False):
        if not siempre and not resumen["pendientes"] and not resumen["detalles"]:
            return

        self.stdout.write(f"Pendientes: {resumen['pendientes']}  "
                          f"enviados: {resumen['enviados']}  "
                          f"fallidos: {resumen['fallidos']}")
        for detalle in resumen["detalles"]:
            self.stdout.write(f"  - {detalle}")
