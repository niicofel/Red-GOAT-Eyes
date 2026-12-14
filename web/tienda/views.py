# ============================================================
# VISTAS DE LAS PAGINAS
# Cada vista arma una pagina HTML con una plantilla Jinja2.
# Los datos que cambian (carrito, pago, panel) los sigue pidiendo
# el JavaScript a la API; las paginas solo dan la estructura.
# ============================================================
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET
from nucleo.services import ProductoService

_productos = ProductoService()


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


# ---------------- Paginas que todavia no se migran ----------------
# Muestran un aviso con el menu ya funcionando. En cada parte de la
# fase 6 una de estas rutas pasa a tener su propia vista y plantilla.
@require_GET
def proximamente(request, titulo, **kwargs):
    return render(request, "proximamente.html", {"titulo": titulo})
