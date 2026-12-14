// ============================================================
// CATALOGO.JS
// Se carga en catalogo.html (/productos/ y /categorias/<slug>/).
// Las tarjetas ya llegan armadas desde el servidor con precio,
// stock y tallas. Aqui solo se abre la ficha del producto (un
// modal de Bootstrap) para elegir talla y cantidad, y se agrega
// al carrito.
// ============================================================
document.addEventListener("DOMContentLoaded", function () {

    const elementoModal = document.getElementById("modal-producto");

    if (!elementoModal) {
        return;
    }

    const modal = bootstrap.Modal.getOrCreateInstance(elementoModal);

    const ficha = {
        imagen: document.getElementById("ficha-imagen"),
        categoria: document.getElementById("ficha-categoria"),
        titulo: document.getElementById("ficha-titulo"),
        precio: document.getElementById("ficha-precio"),
        descripcion: document.getElementById("ficha-descripcion"),
        tallas: document.getElementById("ficha-tallas"),
        aviso: document.getElementById("ficha-aviso"),
        cantidad: document.getElementById("ficha-cantidad"),
        menos: document.getElementById("ficha-menos"),
        mas: document.getElementById("ficha-mas"),
        agregar: document.getElementById("ficha-agregar")
    };

    // Lo que el cliente va eligiendo en la ficha abierta
    const estado = { producto: null, imagen: "", talla: null };


// ---------------- Abrir la ficha al hacer clic en una tarjeta ----------------
    document.querySelectorAll(".producto[data-codigo]").forEach(function (tarjeta) {
        tarjeta.addEventListener("click", function () {
            abrirFicha(tarjeta);
        });
    });


// ---------------- Pedir el detalle y mostrar la ficha ----------------
// Se pide a la API porque el stock de cada talla puede haber cambiado
    async function abrirFicha(tarjeta) {
        let producto;

        try {
            producto = await rgeApi("/productos/" + encodeURIComponent(tarjeta.dataset.codigo));
        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            return;
        }

        estado.producto = producto;
        estado.imagen = tarjeta.dataset.imagen;
        estado.talla = null;

        pintarFicha(producto);
        modal.show();
    }


// ---------------- Llenar la ficha ----------------
// Todo con textContent y createElement, nunca innerHTML, para evitar XSS
    function pintarFicha(producto) {
        ficha.imagen.src = estado.imagen;
        ficha.imagen.alt = producto.nombre;
        ficha.categoria.textContent = producto.categoria || "";
        ficha.titulo.textContent = producto.nombre;
        ficha.precio.textContent = rgeFormatearPrecio(producto.precio_final);
        ficha.descripcion.textContent = producto.descripcion || "";
        ficha.cantidad.value = 1;
        ficha.tallas.textContent = "";

        (producto.tallas || []).forEach(function (talla) {
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "btn-talla";
            boton.textContent = talla.nombre_talla;
            boton.title = talla.descripcion + " - " + talla.stock + " disponibles";
            boton.disabled = !talla.disponible;

            boton.addEventListener("click", function () {
                elegirTalla(boton, talla);
            });

            ficha.tallas.appendChild(boton);

            // La primera talla con stock queda elegida de entrada
            if (talla.disponible && estado.talla === null) {
                elegirTalla(boton, talla);
            }
        });

        ficha.agregar.disabled = estado.talla === null;
        ficha.agregar.textContent = estado.talla === null ? "Sin stock" : "Añadir al carrito";
        actualizarAviso();
    }

    function elegirTalla(boton, talla) {
        ficha.tallas.querySelectorAll(".btn-talla").forEach(function (otro) {
            otro.classList.remove("elegida");
        });

        boton.classList.add("elegida");
        estado.talla = talla;
        ficha.cantidad.value = 1;
        actualizarAviso();
    }

    function actualizarAviso() {
        ficha.aviso.textContent = estado.talla === null
            ? "Este producto no tiene tallas disponibles"
            : "Quedan " + estado.talla.stock + " unidades de esta talla";
    }


// ---------------- Botones - y + de la cantidad ----------------
    ficha.menos.addEventListener("click", function () {
        const valor = parseInt(ficha.cantidad.value, 10);

        if (valor > 1) {
            ficha.cantidad.value = valor - 1;
        }
    });

    ficha.mas.addEventListener("click", function () {
        const valor = parseInt(ficha.cantidad.value, 10);

        if (estado.talla && valor < estado.talla.stock) {
            ficha.cantidad.value = valor + 1;
        } else if (estado.talla) {
            rgeNotificar("Solo quedan " + estado.talla.stock + " unidades de esa talla", "aviso");
        }
    });


// ---------------- Agregar al carrito ----------------
// Antes de agregar le vuelve a preguntar al servidor si hay stock,
// sumando lo que ya estaba en el carrito de esa misma talla
    ficha.agregar.addEventListener("click", async function () {
        const producto = estado.producto;
        const talla = estado.talla;

        if (!producto || !talla) {
            rgeNotificar("Selecciona una talla disponible", "aviso");
            return;
        }

        const cantidad = parseInt(ficha.cantidad.value, 10);
        const carrito = rgeLeerCarrito();

        const existente = carrito.find(function (item) {
            return item.id_producto_talla === talla.id_producto_talla;
        });

        const total = existente ? existente.cantidad + cantidad : cantidad;

        ficha.agregar.disabled = true;

        try {
            const respuesta = await rgeApi("/productos/disponibilidad/" + talla.id_producto_talla +
                                          "?cantidad=" + total);

            if (!respuesta.disponible) {
                rgeNotificar("Solo quedan " + talla.stock + " unidades de esa talla", "aviso");
                return;
            }
        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            return;
        } finally {
            ficha.agregar.disabled = false;
        }

        if (existente) {
            existente.cantidad = total;
            existente.precio = producto.precio_final;
        } else {
            carrito.push({
                codigo: producto.codigo,
                id_producto_talla: talla.id_producto_talla,
                nombre: producto.nombre,
                talla: talla.nombre_talla,
                precio: producto.precio_final,
                imagen: estado.imagen,
                categoria: producto.categoria,
                stock: talla.stock,
                cantidad: cantidad
            });
        }

        rgeGuardarCarrito(carrito);
        rgeNotificar(producto.nombre + " talla " + talla.nombre_talla + " agregado al carrito", "exito");
        modal.hide();
    });

});
