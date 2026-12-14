# ============================================================
# VISTAS DE LAS PAGINAS
# Cada vista arma una pagina HTML con una plantilla Jinja2.
# Los datos que cambian (carrito, pago, panel) los sigue pidiendo
# el JavaScript a la API; las paginas solo dan la estructura.
# ============================================================
from api.sesion import usuario_actual
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET
from nucleo.services import AuthService, ProductoService

_productos = ProductoService()
_auth = AuthService()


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


# ---------------- Paginas que todavia no se migran ----------------
# Muestran un aviso con el menu ya funcionando. En cada parte de la
# fase 6 una de estas rutas pasa a tener su propia vista y plantilla.
@require_GET
def proximamente(request, titulo, **kwargs):
    return render(request, "proximamente.html", {"titulo": titulo})
