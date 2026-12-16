# ============================================================
# URLS DE LA API
# Todas cuelgan de /api/ (ver config/urls.py). Van sin barra
# final, igual que en Flask, para que el JavaScript no cambie.
# OJO con el orden: las rutas con <codigo> van al final de cada
# grupo, porque si no capturarian "destacados", "mios", "todos"...
# como si fueran un codigo.
# ============================================================
from django.urls import path

from api.vistas import auth, categorias, contacto, pedidos, productos, reportes

urlpatterns = [
    # ---------------- Catalogos ----------------
    path("categorias", categorias.categorias),
    path("ciudades", categorias.ciudades),

    # ---------------- Productos ----------------
    path("productos", productos.listar),
    path("productos/destacados", productos.destacados),
    path("productos/inventario", productos.inventario),
    path("productos/reponer", productos.reponer),
    path("productos/disponibilidad/<int:id_producto_talla>", productos.disponibilidad),
    path("productos/gestion", productos.gestion),
    path("productos/gestion/nuevo", productos.gestion_crear),
    path("productos/gestion/<str:codigo>", productos.gestion_editar),
    path("productos/gestion/<str:codigo>/activo", productos.gestion_activo),
    path("productos/<str:codigo>", productos.detalle),

    # ---------------- Contacto ----------------
    path("contacto", contacto.enviar),
    path("contacto/asuntos", contacto.asuntos),
    path("contacto/mensajes", contacto.mensajes),
    path("contacto/mensajes/<int:id_mensaje>", contacto.marcar),

    # ---------------- Cuentas y sesion ----------------
    path("auth/login", auth.login),
    path("auth/registro", auth.registro),
    path("auth/logout", auth.logout),
    path("auth/sesion", auth.sesion),
    path("auth/direcciones", auth.direcciones),

    # ---------------- Pedidos ----------------
    path("pedidos", pedidos.crear),
    path("pedidos/calcular", pedidos.calcular),
    path("pedidos/metodos-pago", pedidos.metodos_pago),
    path("pedidos/mios", pedidos.mios),
    path("pedidos/todos", pedidos.todos),
    path("pedidos/correos/estado", pedidos.correos_estado),
    path("pedidos/correos/procesar", pedidos.correos_procesar),
    path("pedidos/<str:codigo>", pedidos.detalle),
    path("pedidos/<str:codigo>/estado", pedidos.cambiar_estado),

    # ---------------- Reportes del panel ----------------
    path("reportes/resumen", reportes.resumen),
    path("reportes/ventas", reportes.ventas),
    path("reportes/clientes", reportes.clientes),
    path("reportes/stock", reportes.stock),
    path("reportes/mensajes", reportes.mensajes),
]
