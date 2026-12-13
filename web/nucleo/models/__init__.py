from nucleo.models.accesorio import Accesorio
from nucleo.models.administrador import Administrador
from nucleo.models.carrito import Carrito
from nucleo.models.categoria import Categoria
from nucleo.models.cliente import Cliente
from nucleo.models.detalle_pedido import DetallePedido
from nucleo.models.direccion import Direccion
from nucleo.models.hoodie import Hoodie
from nucleo.models.mensaje import Mensaje
from nucleo.models.pantalon import Pantalon
from nucleo.models.pedido import Pedido
from nucleo.models.persona import Persona
from nucleo.models.producto import Producto
from nucleo.models.talla import ProductoTalla, Talla

__all__ = [
    "Accesorio",
    "Administrador",
    "Carrito",
    "Categoria",
    "Cliente",
    "DetallePedido",
    "Direccion",
    "Hoodie",
    "Mensaje",
    "Pantalon",
    "Pedido",
    "Persona",
    "Producto",
    "ProductoTalla",
    "Talla",
]

TIPOS_PRODUCTO = {
    "Hoodies": Hoodie,
    "Pantalones": Pantalon,
    "Accesorios": Accesorio,
}


def crear_producto(categoria, **datos):
    clase = TIPOS_PRODUCTO.get(categoria)
    if clase is None:
        raise ValueError(f"No existe una clase de producto para la categoria '{categoria}'")
    return clase(**datos)
