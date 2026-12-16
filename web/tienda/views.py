# ============================================================
# VISTAS DE LAS PAGINAS
# Cada vista arma una pagina HTML con una plantilla Jinja2.
# Los datos que cambian (carrito, pago, panel) los sigue pidiendo
# el JavaScript a la API; las paginas solo dan la estructura.
# ============================================================
from api.sesion import usuario_actual
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET
from nucleo.models import Pedido
from nucleo.repositories import MensajeRepository
from nucleo.services import AuthService, PedidoService, ProductoService

_productos = ProductoService()
_auth = AuthService()
_pedidos = PedidoService()
_mensajes = MensajeRepository()


# ---------------- Portada ----------------
@require_GET
def inicio(request):
    return render(request, "inicio.html")


# ---------------- Las 3 categorias ----------------
@require_GET
def categorias(request):
    activas = [c for c in _productos.categorias() if c["activa"]]
    return render(request, "categorias.html", {"categorias": activas})


# ---------------- Catalogo: todos los productos o los de una categoria ----------------
# /productos/ muestra los 24 y /categorias/hoodies/ solo los hoodies.
# Las tarjetas salen de la base: ya no se escriben a mano en el HTML.
@require_GET
def catalogo(request, slug=None):
    categoria = None
    if slug is not None:
        categoria = next((c for c in _productos.categorias()
                          if c["slug"] == slug and c["activa"]), None)
        if categoria is None:
            raise Http404("No existe esa categoria")

    return render(request, "catalogo.html", {
        "categoria": categoria,
        "productos": _productos.catalogo(slug),
    })


# ---------------- Login y registro ----------------
# Si viene del carrito, la URL trae ?destino=pago: se muestra un aviso
# y despues de entrar vuelve al pago. Si ya tiene sesion, no tiene
# sentido mostrarle el formulario: se le manda a donde iba.
def _viene_del_carrito(request):
    return request.GET.get("destino") == "pago"


def _a_donde_va(request):
    if usuario_actual(request)["rol"] == "administrador":
        return redirect("panel")
    return redirect("pago" if _viene_del_carrito(request) else "productos")


@require_GET
def login(request):
    if usuario_actual(request):
        return _a_donde_va(request)
    return render(request, "login.html", {
        "viene_del_carrito": _viene_del_carrito(request),
    })


# Las ciudades salen de la base y se escriben directo en el <select>
@require_GET
def registro(request):
    if usuario_actual(request):
        return _a_donde_va(request)
    return render(request, "registro.html", {
        "viene_del_carrito": _viene_del_carrito(request),
        "ciudades": _auth.obtener_ciudades(),
    })


# ---------------- El IVA para mostrar: "15" ----------------
# Sale de fn_tasa_iva() en la base, la misma que usa el cobro
def _porcentaje_iva():
    return f"{PedidoService._tasa_iva() * 100:.2f}".rstrip("0").rstrip(".")


# ---------------- Carrito ----------------
# El carrito vive en el navegador (localStorage) y carrito.js dibuja
# sus lineas. El servidor decide a donde lleva el boton de pagar.
@require_GET
def carrito(request):
    actual = usuario_actual(request)
    return render(request, "carrito.html", {
        "con_sesion": actual is not None,
        "es_admin": actual is not None and actual["rol"] == "administrador",
        "porcentaje_iva": _porcentaje_iva(),
    })


# ---------------- Pago ----------------
# Sin sesion va al login; un administrador no puede comprar. Los metodos
# de pago y la direccion principal del cliente salen de la base.
@require_GET
def pago(request):
    actual = usuario_actual(request)
    if actual is None:
        return redirect(reverse("login") + "?destino=pago")
    if actual["rol"] == "administrador":
        return redirect("carrito")

    direcciones = _auth.obtener_direcciones(actual["id_usuario"])
    return render(request, "pago.html", {
        "cliente": actual,
        "metodos": _pedidos.metodos_pago(),
        "direccion": direcciones[0]["calle_principal"] if direcciones else "",
        "porcentaje_iva": _porcentaje_iva(),
    })


# ---------------- Comprobante de la compra ----------------
# /gracias/RGE-2026-0001/ lee el pedido de la base. Solo lo ve su
# dueno o un administrador; a cualquier otro le responde 404.
@require_GET
def gracias(request, codigo):
    actual = usuario_actual(request)
    if actual is None:
        return redirect("login")

    pedido = _pedidos.obtener(codigo)
    es_suyo = pedido is not None and (actual["rol"] == "administrador"
                                      or pedido["email"] == actual["email"])
    if not es_suyo:
        raise Http404("No existe ese pedido")
    return render(request, "gracias.html", {"pedido": pedido})


# ---------------- Contacto ----------------
# Asuntos y ciudades salen de la base. Si hay sesion, el nombre y el
# correo ya vienen llenos; validaciones.js solo valida y envia.
@require_GET
def contacto(request):
    actual = usuario_actual(request)
    return render(request, "contacto.html", {
        "asuntos": _mensajes.obtener_asuntos(),
        "ciudades": _auth.obtener_ciudades(),
        "nombre": actual["nombre"] if actual else "",
        "email": actual["email"] if actual else "",
    })


# ---------------- Panel de administracion ----------------
# Solo entra un administrador. Los datos de cada pestana los pide
# admin.js a la API; aqui se decide que puede hacer segun su nivel
# y se le pasan las transiciones de estado de los pedidos.
@require_GET
def panel(request):
    actual = usuario_actual(request)
    if actual is None:
        return redirect("login")
    if actual["rol"] != "administrador":
        return redirect("inicio")

    return render(request, "panel.html", {
        "admin": actual,
        "puede_gestionar": actual["nivel_acceso"] >= 2,          # reponer stock y cambiar estados
        "puede_editar_productos": actual["nivel_acceso"] >= 3,   # crear, editar y desactivar
        "transiciones": Pedido.TRANSICIONES,
    })
