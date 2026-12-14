// ============================================================
// PAGO.JS
// Solo en pago.html. La sesion ya la reviso el servidor: sin
// sesion no se llega a esta pagina. Aqui se arma el resumen,
// se valida el formulario y se registra el pedido en la base.
// ============================================================
document.addEventListener("DOMContentLoaded", async function () {

    const formulario = document.getElementById("pagoForm");

    if (!formulario) {
        return;
    }

    const campoEmail     = document.getElementById("pago-email");
    const campoDireccion = document.getElementById("pago-direccion");
    const botonPagar     = document.getElementById("btn-pagar");


// ---------------- Comprobar que el carrito no este vacio ----------------
    const carrito = await rgeSincronizarCarrito();

    if (carrito.length === 0) {
        rgeNotificar("Tu carrito esta vacio", "aviso");
        setTimeout(function () {
            window.location.href = formulario.dataset.productos;
        }, 1200);
        return;
    }

    await pintarResumen(carrito);

    formulario.addEventListener("submit", async function (evento) {
        evento.preventDefault();

        if (!validarPago()) {
            return;
        }

        await procesarPago();
    });

    // Al marcar la casilla se quita el aviso rojo, sin esperar a enviar otra vez
    document.getElementById("pago-confirmo").addEventListener("change", function () {
        if (this.checked) {
            this.classList.remove("is-invalid");
        }
    });


// ---------------- Resumen del pedido ----------------
// Los totales los calcula el servidor. Si no puede (por ejemplo,
// porque ya no hay stock), no se deja pagar.
    async function pintarResumen(items) {
        const contenedor = document.getElementById("pago-items");
        contenedor.textContent = "";

        items.forEach(function (item) {
            const fila = document.createElement("div");
            fila.className = "resumen-linea";

            const nombre = document.createElement("span");
            nombre.textContent = item.nombre + (item.talla ? " (" + item.talla + ")" : "") +
                                 "  x" + item.cantidad;

            const precio = document.createElement("span");
            precio.textContent = rgeFormatearPrecio(item.precio * item.cantidad);

            fila.appendChild(nombre);
            fila.appendChild(precio);
            contenedor.appendChild(fila);
        });

        let totales;

        try {
            totales = await rgeCalcularTotalesServidor(items);
        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            botonPagar.disabled = true;
            return;
        }

        document.getElementById("pago-subtotal").textContent = rgeFormatearPrecio(totales.subtotal);
        document.getElementById("pago-iva").textContent      = rgeFormatearPrecio(totales.iva);
        document.getElementById("pago-total").textContent    = rgeFormatearPrecio(totales.total);
        botonPagar.disabled = false;
    }


// ---------------- Saber que metodo eligio el usuario ----------------
// Cada opcion ya trae el id_metodo de la base en su value
    function idMetodoSeleccionado() {
        const marcado = formulario.querySelector('input[name="metodo"]:checked');
        return marcado ? parseInt(marcado.value, 10) : null;
    }


// ---------------- Validar el formulario ----------------
    function validarPago() {
        let valido = true;

        if (!rgeEmailValido(campoEmail.value)) {
            mostrarError(campoEmail, "Ingrese un correo válido para recibir su recibo.");
            valido = false;
        } else {
            limpiarError(campoEmail);
        }

        if (campoDireccion.value.trim().length < 5) {
            mostrarError(campoDireccion, "Ingrese una dirección de entrega válida.");
            valido = false;
        } else {
            limpiarError(campoDireccion);
        }

        const errorMetodo = document.getElementById("error-metodo");
        if (idMetodoSeleccionado() === null) {
            errorMetodo.textContent = "Seleccione un método de pago.";
            valido = false;
        } else {
            errorMetodo.textContent = "";
        }

        const confirmo = document.getElementById("pago-confirmo");
        confirmo.classList.toggle("is-invalid", !confirmo.checked);
        if (!confirmo.checked) {
            valido = false;
        }

        return valido;
    }


// ---------------- Registrar el pedido ----------------
// Manda los items con su id_producto_talla y abre el comprobante
    async function procesarPago() {
        const textoOriginal = botonPagar.textContent;
        botonPagar.disabled = true;
        botonPagar.textContent = "Procesando pago...";

        const items = rgeLeerCarrito().map(function (item) {
            return {
                id_producto_talla: item.id_producto_talla,
                cantidad: item.cantidad
            };
        });

        try {
            const respuesta = await rgeApi("/pedidos", {
                cuerpo: {
                    items: items,
                    email: campoEmail.value.trim(),
                    id_metodo_pago: idMetodoSeleccionado(),
                    direccion: campoDireccion.value.trim(),
                    referencia: document.getElementById("pago-referencia").value.trim()
                }
            });

            rgeVaciarCarrito();
            rgeNotificar("Pago confirmado. Generando tu recibo...", "exito");

            // data-gracias es "/gracias/CODIGO/": se cambia CODIGO por el del pedido
            const codigo = encodeURIComponent(respuesta.pedido.codigo_pedido);
            setTimeout(function () {
                window.location.href = formulario.dataset.gracias.replace("CODIGO", codigo);
            }, 1000);

        } catch (error) {
            botonPagar.disabled = false;
            botonPagar.textContent = textoOriginal;

            if (error.codigo === "STOCK_INSUFICIENTE") {
                rgeNotificar(error.mensaje, "aviso");
                await rgeSincronizarCarrito();
                await pintarResumen(rgeLeerCarrito());
                return;
            }

            if (error.codigo === "SIN_SESION") {
                rgeNotificar("Tu sesion expiro. Inicia sesion de nuevo.", "aviso");
                setTimeout(function () {
                    window.location.href = formulario.dataset.login;
                }, 1200);
                return;
            }

            if (error.campo === "direccion" || error.campo === "id_ciudad") {
                mostrarError(campoDireccion, error.mensaje);
                return;
            }

            if (error.campo === "email") {
                mostrarError(campoEmail, error.mensaje);
                return;
            }

            rgeNotificar(error.mensaje, "aviso");
        }
    }


// ---------------- Mostrar y limpiar errores ----------------
// Bootstrap pinta en rojo el campo con is-invalid y muestra el
// texto del .invalid-feedback que esta justo debajo
    function mostrarError(elemento, mensaje) {
        const aviso = elemento.parentElement.querySelector(".invalid-feedback");

        if (aviso) {
            aviso.textContent = mensaje;
        }
        elemento.classList.add("is-invalid");
    }

    function limpiarError(elemento) {
        const aviso = elemento.parentElement.querySelector(".invalid-feedback");

        if (aviso) {
            aviso.textContent = "";
        }
        elemento.classList.remove("is-invalid");
    }

});
