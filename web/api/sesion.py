# ============================================================
# SESION
# Quien esta conectado. Antes: routes/sesion.py de Flask.
# Django guarda la sesion firmada dentro de una cookie y la deja
# en request.session (en Flask era el objeto global session).
# En la 5C se agregan abrir/cerrar sesion y los decoradores.
# ============================================================


# ---------------- Saber quien esta conectado ----------------
def usuario_actual(request):
    sesion = request.session
    if "id_usuario" not in sesion:
        return None
    return {
        "id_usuario": sesion["id_usuario"],
        "email": sesion.get("email"),
        "rol": sesion.get("rol"),
        "nombre": sesion.get("nombre"),
        "nivel_acceso": sesion.get("nivel_acceso", 0),
    }
