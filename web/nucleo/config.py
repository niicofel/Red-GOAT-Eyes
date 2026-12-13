"""
Configuracion del nucleo: lo que antes era app/config.py en Flask.
Los valores salen de las variables de entorno del contenedor (.env).
"""
import os


def _entero(clave, defecto):
    try:
        return int(os.getenv(clave, defecto))
    except (TypeError, ValueError):
        return int(defecto)


def _booleano(clave, defecto=False):
    valor = os.getenv(clave)
    if valor is None:
        return defecto
    return valor.strip().lower() in ("1", "true", "si", "yes", "on")


class Config:

    # ---------------- Seguridad ----------------
    BCRYPT_ROUNDS = _entero("BCRYPT_ROUNDS", 12)

    # ---------------- Negocio ----------------
    # Provisional: en la fase 4C se lee de fn_tasa_iva() para que exista un solo IVA
    IVA_PORCENTAJE = 0.15

    # ---------------- Correo SMTP ----------------
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PUERTO = _entero("SMTP_PUERTO", 587)
    SMTP_USUARIO = os.getenv("SMTP_USUARIO", "")
    SMTP_CLAVE = os.getenv("SMTP_CLAVE", "")
    SMTP_REMITENTE = os.getenv("SMTP_REMITENTE", "Red Goat Eyes")
    SMTP_USAR_TLS = _booleano("SMTP_USAR_TLS", True)
