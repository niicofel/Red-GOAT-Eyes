# ============================================================
# VISTAS DE LAS PAGINAS
# Cada vista arma una pagina HTML con una plantilla Jinja2.
# Los datos que cambian (carrito, pago, panel) los sigue pidiendo
# el JavaScript a la API; las paginas solo dan la estructura.
# ============================================================
from django.shortcuts import render
from django.views.decorators.http import require_GET


# ---------------- Portada ----------------
@require_GET
def inicio(request):
    return render(request, "inicio.html")


# ---------------- Paginas que todavia no se migran ----------------
# Muestran un aviso con el menu ya funcionando. En cada parte de la
# fase 6 una de estas rutas pasa a tener su propia vista y plantilla.
@require_GET
def proximamente(request, titulo, **kwargs):
    return render(request, "proximamente.html", {"titulo": titulo})
