# ============================================================
# PRUEBA DE INTEGRACION
# Recorre la tienda de punta a punta contra la base real:
# registro, login, compra, precios, IVA y transacciones.
# Todo corre dentro de una transaccion que se deshace al final,
# asi la base queda exactamente como estaba.
#
# Uso:  docker compose exec web python pruebas/prueba_integracion.py
#
# Nota: cada ejecucion gasta 2 numeros de pedido (RGE-AAAA-0001...).
# Las secuencias de PostgreSQL nunca retroceden, ni con ROLLBACK.
# ============================================================
import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.db import transaction
from nucleo.database import consultar_valor
from nucleo.models import Carrito, Pedido, Producto
from nucleo.services import AuthService, CorreoService, PedidoService, ProductoService
from nucleo.utils.excepciones import CredencialesInvalidas, ErrorRedGoatEyes

TOTAL = 0
FALLOS = 0


def comprobar(descripcion, condicion):
    global TOTAL, FALLOS
    TOTAL += 1
    if condicion:
        print(f"  [OK]    {descripcion}")
    else:
        FALLOS += 1
        print(f"  [FALLO] {descripcion}")


def titulo(texto):
    print()
    print("=" * 66)
    print(f"  {texto}")
    print("=" * 66)


def estado_bd(id_producto_talla):
    return (consultar_valor("SELECT COUNT(*) FROM pedido"),
            consultar_valor("SELECT COUNT(*) FROM direccion_envio"),
            consultar_valor("SELECT stock FROM producto_talla WHERE id_producto_talla = %s",
                            (id_producto_talla,)))


# ---------------- Catalogo ----------------
def probar_catalogo(productos):
    titulo("CATALOGO")
    catalogo = productos.catalogo()
    disponibles = consultar_valor("SELECT COUNT(*) FROM v_catalogo_publico WHERE disponible")
    comprobar(f"El catalogo tiene los {disponibles} productos disponibles de la base",
              len(catalogo) == disponibles > 0)
    comprobar("Hay 3 categorias", len(productos.categorias()) == 3)
    tallas = [t["nombre_talla"] for t in productos.detalle("RGE-HOO-004")["tallas"]]
    comprobar("Un hoodie tiene las tallas S, M, L y XL", tallas == ["S", "M", "L", "XL"])
    return catalogo


# ---------------- Un solo IVA ----------------
def probar_iva():
    titulo("UN SOLO IVA")
    tasa = PedidoService._tasa_iva()
    comprobar(f"fn_tasa_iva() de la base es 0.15 (es {tasa})", tasa == Decimal("0.15"))
    comprobar("Producto.IVA coincide con la base", Producto.IVA == tasa)
    comprobar("Carrito.IVA coincide con la base", Carrito.IVA == tasa)
    comprobar("Pedido.IVA coincide con la base", Pedido.IVA == tasa)


# ---------------- Registro y login ----------------
def probar_cuentas():
    titulo("REGISTRO Y LOGIN")
    auth = AuthService()
    cliente = auth.registrar({
        "email": "integracion@example.com", "password": "clave-segura-123",
        "nombres": "Cliente", "apellidos": "Prueba", "cedula": "1712345675",
        "telefono": "0991234567", "id_ciudad": 1})
    comprobar("El cliente se registra", cliente is not None and cliente.obtener_rol() == "cliente")

    usuario = auth.iniciar_sesion("integracion@example.com", "clave-segura-123")
    comprobar("Inicia sesion con la clave correcta", usuario.id_usuario == cliente.id_usuario)

    try:
        auth.iniciar_sesion("integracion@example.com", "otra-clave")
        comprobar("Rechaza una clave incorrecta", False)
    except CredencialesInvalidas:
        comprobar("Rechaza una clave incorrecta", True)
    return cliente


# ---------------- La transaccion del pedido ----------------
def probar_transaccion(cliente, id_producto_talla):
    titulo("PEDIDO EN UNA SOLA TRANSACCION")
    servicio = PedidoService()
    datos = {"email": cliente.email, "id_metodo_pago": 1, "direccion": "Av. de prueba 123",
             "id_ciudad": 1, "items": [{"id_producto_talla": id_producto_talla, "cantidad": 2}]}
    antes = estado_bd(id_producto_talla)

    original = servicio._pedidos.cambiar_estado

    def fallar(*args, **kwargs):
        raise ErrorRedGoatEyes("fallo simulado al pasar a Pagado", "SIMULADO")

    servicio._pedidos.cambiar_estado = fallar
    try:
        servicio.registrar(cliente.id_usuario, datos)
        comprobar("Un fallo al pasar a Pagado detiene la compra", False)
    except ErrorRedGoatEyes:
        comprobar("Un fallo al pasar a Pagado detiene la compra", True)
    finally:
        servicio._pedidos.cambiar_estado = original

    comprobar("Tras el fallo no queda pedido, direccion ni stock descontado",
              estado_bd(id_producto_talla) == antes)


# ---------------- Precio de la pagina = precio cobrado ----------------
def probar_precios(cliente, catalogo):
    titulo("PRECIO DE LA PAGINA = PRECIO COBRADO (todos los productos)")
    items = [{"id_producto_talla": p["id_producto_talla"], "cantidad": 1} for p in catalogo]
    calculo = PedidoService().calcular_totales(items)
    pedido = PedidoService().registrar(cliente.id_usuario, {
        "email": cliente.email, "id_metodo_pago": 1, "direccion": "Av. de prueba 123",
        "id_ciudad": 1, "items": items})

    pagina = {p["codigo"]: p["precio_final"] for p in catalogo}
    cobrado = {d["codigo"]: d["precio_unitario"] for d in pedido["detalles"]}
    distintos = [c for c in pagina if pagina[c] != cobrado.get(c)]
    comprobar(f"Los {len(pagina)} productos se cobran al precio que muestra la pagina",
              not distintos)
    if distintos:
        print("          distintos:", distintos)

    comprobar("El pedido queda en estado Pagado", pedido["estado"] == "Pagado")
    comprobar("El total del pago coincide con el total guardado",
              calculo["subtotal"] == pedido["subtotal"] and calculo["iva"] == pedido["iva"]
              and calculo["total"] == pedido["total"])
    comprobar("El recibo queda en la cola de correos",
              consultar_valor("SELECT COUNT(*) FROM envio_correo WHERE id_pedido = %s",
                              (pedido["id_pedido"],)) == 1)


# ---------------- HTML escapado en los correos ----------------
def probar_correos():
    titulo("HTML ESCAPADO EN LOS CORREOS")
    html = CorreoService._html_contacto({
        "nombre": "<b>Hola</b>", "email": "a@b.com", "ciudad": "Quito",
        "asunto": "Consulta", "descripcion": '<a href="http://falso">Haz clic</a>'})
    comprobar("Un enlace escrito en el formulario no llega como enlace", "<a href" not in html)
    comprobar("Llega escapado como texto", "&lt;a href=" in html)


def main():
    print()
    print("#" * 66)
    print("#  RED GOAT EYES - Prueba de integracion contra la base")
    print("#" * 66)

    productos = ProductoService()
    with transaction.atomic():
        catalogo = probar_catalogo(productos)
        probar_iva()
        cliente = probar_cuentas()
        id_producto_talla = productos.detalle("RGE-HOO-004")["tallas"][1]["id_producto_talla"]
        probar_transaccion(cliente, id_producto_talla)
        probar_precios(cliente, catalogo)
        probar_correos()
        transaction.set_rollback(True)

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("  La base quedo como estaba: todo se deshizo con ROLLBACK")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
