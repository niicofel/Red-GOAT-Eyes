// ============================================================
// CARRITO.JS
// Solo en carrito.html. Dibuja las lineas guardadas en el
// navegador y pide los totales al servidor. Cada talla es una
// linea aparte, por eso todo se identifica con id_producto_talla.
// A donde lleva "Continuar al pago" ya lo decidio el servidor.
// ============================================================
document.addEventListener("DOMContentLoaded", async function () {


// ---------------- Elementos de la pagina ----------------
    const contenedor = document.getElementById("carrito-items");
    const vacio      = document.getElementById("carrito-vacio");
    const continuar  = document.getElementById("btn-continuar");   // no existe si es admin

    if (!contenedor) {
        return;
    }

    await rgeSincronizarCarrito();
    await pintarCarrito();


// ---------------- Dibujar el carrito ----------------
// Si esta vacio muestra el mensaje y desactiva el boton de pagar
    async function pintarCarrito() {
        const carrito = rgeLeerCarrito();
        contenedor.textContent = "";
        vacio.classList.toggle("d-none", carrito.length > 0);

        if (carrito.length === 0) {
            activarContinuar(false);
            actualizarResumen({ subtotal: 0, iva: 0, total: 0 });
            return;
        }

        carrito.forEach(function (item) {
            contenedor.appendChild(crearFila(item));
        });

        try {
            actualizarResumen(await rgeCalcularTotalesServidor(carrito));
            activarContinuar(true);
        } catch (error) {
            // Sin totales del servidor no se deja continuar (por ejemplo, si falta stock)
            actualizarResumen(null);
            activarContinuar(false);
            rgeNotificar(error.mensaje, "aviso");
        }
    }

    function activarContinuar(activo) {
        if (continuar) {
            continuar.classList.toggle("disabled", !activo);
            continuar.setAttribute("aria-disabled", activo ? "false" : "true");
        }
    }


// ---------------- Una linea del carrito ----------------
// Todo con createElement y textContent, nunca innerHTML
    function crearFila(item) {
        const fila = crear("article", "carrito-item");

        const imagen = document.createElement("img");
        imagen.className = "carrito-item-imagen";
        imagen.src = item.imagen;
        imagen.alt = item.nombre;

        const datos = crear("div", "flex-grow-1");
        datos.appendChild(crear("h3", "carrito-item-nombre", item.nombre));
        datos.appendChild(crear("p", "carrito-item-categoria",
            item.talla ? item.categoria + "  ·  Talla " + item.talla : item.categoria));
        datos.appendChild(crear("p", "carrito-item-precio",
            rgeFormatearPrecio(item.precio * item.cantidad)));

        const acciones = crear("div", "d-flex flex-column align-items-end gap-2");

        const control = crear("div", "selector-cantidad");
        const menos = crear("button", "btn-cant", "-");
        menos.type = "button";
        menos.setAttribute("aria-label", "Quitar una unidad");
        menos.addEventListener("click", function () {
            cambiarCantidad(item.id_producto_talla, -1);
        });

        const cantidad = crear("span", "carrito-item-cantidad", item.cantidad);

        const mas = crear("button", "btn-cant", "+");
        mas.type = "button";
        mas.setAttribute("aria-label", "Agregar una unidad");
        mas.addEventListener("click", function () {
            cambiarCantidad(item.id_producto_talla, 1);
        });

        control.appendChild(menos);
        control.appendChild(cantidad);
        control.appendChild(mas);

        const eliminar = crear("button", "btn-eliminar", "Eliminar");
        eliminar.type = "button";
        eliminar.addEventListener("click", function () {
            eliminarItem(item.id_producto_talla);
        });

        acciones.appendChild(control);
        acciones.appendChild(eliminar);

        fila.appendChild(imagen);
        fila.appendChild(datos);
        fila.appendChild(acciones);
        return fila;
    }

    function crear(etiqueta, clases, texto) {
        const elemento = document.createElement(etiqueta);
        elemento.className = clases;
        if (texto !== undefined) {
            elemento.textContent = texto;
        }
        return elemento;
    }


// ---------------- Cambiar cantidad con - y + ----------------
// Consulta el stock de esa talla antes de dejar subir
    async function cambiarCantidad(idProductoTalla, cambio) {
        const carrito = rgeLeerCarrito();

        const item = carrito.find(function (producto) {
            return producto.id_producto_talla === idProductoTalla;
        });

        if (!item) {
            return;
        }

        const nueva = item.cantidad + cambio;

        if (nueva <= 0) {
            await eliminarItem(idProductoTalla);
            return;
        }

        try {
            const respuesta = await rgeApi("/productos/disponibilidad/" +
                idProductoTalla + "?cantidad=" + nueva);

            if (!respuesta.disponible) {
                rgeNotificar("No hay mas unidades disponibles de " + item.nombre +
                             (item.talla ? " talla " + item.talla : ""), "aviso");
                return;
            }
        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            return;
        }

        item.cantidad = nueva;
        rgeGuardarCarrito(carrito);
        await pintarCarrito();
    }


// ---------------- Quitar una linea ----------------
    async function eliminarItem(idProductoTalla) {
        const carrito = rgeLeerCarrito().filter(function (producto) {
            return producto.id_producto_talla !== idProductoTalla;
        });

        rgeGuardarCarrito(carrito);
        rgeNotificar("Producto eliminado del carrito", "aviso");
        await pintarCarrito();
    }


// ---------------- Escribir subtotal, IVA y total ----------------
// Con null (el servidor no pudo calcular) muestra una raya
    function actualizarResumen(totales) {
        document.getElementById("resumen-subtotal").textContent =
            totales ? rgeFormatearPrecio(totales.subtotal) : "—";
        document.getElementById("resumen-iva").textContent =
            totales ? rgeFormatearPrecio(totales.iva) : "—";
        document.getElementById("resumen-total").textContent =
            totales ? rgeFormatearPrecio(totales.total) : "—";
    }

});
