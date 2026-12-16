// ============================================================
// ADMIN.JS
// Solo en panel.html. El servidor ya comprobo que es administrador
// y las pestanas las maneja Bootstrap. Aqui se llenan las tablas con
// la API, se crean y editan productos, se repone stock, se cambia el
// estado de los pedidos y se marcan los mensajes como leidos o respondidos.
// ============================================================
document.addEventListener("DOMContentLoaded", async function () {

    const panel = document.getElementById("panel");

    if (!panel) {
        return;
    }

    // Lo que dejo el servidor en el HTML
    const puedeGestionar = panel.dataset.puedeGestionar === "si";
    const puedeEditarProductos = panel.dataset.puedeEditarProductos === "si";
    const transiciones = JSON.parse(document.getElementById("transiciones").textContent);
    const modalMensaje = bootstrap.Modal.getOrCreateInstance(document.getElementById("modal-mensaje"));
    let mensajeAbierto = null;

    // Productos: lo ultimo que llego de la API y el que se esta editando
    const formProducto = document.getElementById("form-producto");   // solo existe con nivel 3
    const modalProducto = formProducto
        ? bootstrap.Modal.getOrCreateInstance(document.getElementById("modal-producto"))
        : null;
    let datosProductos = { productos: [], categorias: [], tallas: [] };
    let productoEditado = null;


// ---------------- Botones y formularios ----------------
    document.getElementById("btn-rpt1").addEventListener("click", cargarVentas);
    document.getElementById("filtro-inventario").addEventListener("change", cargarInventario);

    const formReponer = document.getElementById("form-reponer");   // no existe con nivel 1
    if (formReponer) {
        formReponer.addEventListener("submit", reponerStock);
    }

    if (formProducto) {
        document.getElementById("btn-nuevo-producto").addEventListener("click", abrirNuevoProducto);
        document.getElementById("prod-categoria").addEventListener("change", dibujarTallas);
        document.getElementById("prod-foto").addEventListener("change", vistaPreviaFoto);
        formProducto.addEventListener("submit", guardarProducto);
        formProducto.addEventListener("input", function (evento) {
            limpiarError(evento.target);   // al corregir un campo se le quita el rojo
        });
    }

    document.getElementById("btn-marcar-leido").addEventListener("click", function () {
        marcarMensaje("leido");
    });
    document.getElementById("btn-marcar-respondido").addEventListener("click", function () {
        marcarMensaje("respondido");
    });


// ---------------- Cargar todo en paralelo ----------------
// Siete peticiones a la vez tardan lo que la mas lenta, no la suma
    await Promise.all([
        cargarResumen(),
        cargarVentas(),
        cargarClientes(),
        cargarProductos(),
        cargarInventario(),
        cargarPedidos(),
        cargarMensajes()
    ]);


// ---------------- Tarjetas de indicadores ----------------
    async function cargarResumen() {
        const caja = document.getElementById("resumen-admin");
        let datos;

        try {
            datos = await rgeApi("/reportes/resumen");
        } catch (error) {
            caja.textContent = error.mensaje;
            return;
        }

        const tarjetas = [
            ["Productos activos", datos.productos, false],
            ["Clientes", datos.clientes, false],
            ["Pedidos", datos.pedidos, false],
            ["Mensajes sin leer", datos.mensajes_pendientes, datos.mensajes_pendientes > 0],
            ["Alertas de stock", datos.alertas_stock, datos.alertas_stock > 0]
        ];

        caja.textContent = "";

        // Cada tarjeta: [etiqueta, valor, si va en rojo]
        tarjetas.forEach(function (tarjeta) {
            const columna = crear("div", "col");
            const cuadro = crear("div", "kpi-card" + (tarjeta[2] ? " kpi-alerta" : ""));
            cuadro.appendChild(crear("span", "kpi-valor", tarjeta[1]));
            cuadro.appendChild(crear("span", "kpi-etiqueta", tarjeta[0]));
            columna.appendChild(cuadro);
            caja.appendChild(columna);
        });
    }


// ---------------- Reporte 1: ventas por categoria ----------------
// Se puede filtrar por fechas
    async function cargarVentas() {
        const parametros = new URLSearchParams();
        const desde = valorCampo("rpt1-desde");
        const hasta = valorCampo("rpt1-hasta");

        if (desde) {
            parametros.set("desde", desde);
        }
        if (hasta) {
            parametros.set("hasta", hasta);
        }

        const consulta = parametros.toString() ? "?" + parametros.toString() : "";

        await llenar("tabla-rpt1", "/reportes/ventas" + consulta, "filas", function (fila) {
            return [
                fila.categoria,
                fila.productos_vendidos,
                fila.unidades,
                rgeFormatearPrecio(fila.total_vendido),
                "#" + fila.ranking
            ];
        });
    }


// ---------------- Reporte 2: ranking de clientes ----------------
    async function cargarClientes() {
        await llenar("tabla-rpt2", "/reportes/clientes", "filas", function (fila) {
            return [
                fila.cliente,
                fila.ciudad,
                fila.pedidos,
                rgeFormatearPrecio(fila.total_comprado),
                rgeFormatearPrecio(fila.ticket_promedio),
                formatearFecha(fila.ultima_compra)
            ];
        });
    }


// ---------------- Tabla de productos ----------------
// Todos, tambien los inactivos y los agotados (la tienda no los muestra).
// Con nivel 3 cada fila trae los botones Editar y Activar/Desactivar
    async function cargarProductos() {
        const tabla = document.getElementById("tabla-productos");
        const cuerpo = tabla.querySelector("tbody");
        const columnas = tabla.querySelectorAll("thead th").length;

        mensajeEnTabla(cuerpo, columnas, "Cargando...");

        try {
            datosProductos = await rgeApi("/productos/gestion");
        } catch (error) {
            mensajeEnTabla(cuerpo, columnas, error.mensaje);
            return;
        }

        const productos = datosProductos.productos;
        const inactivos = productos.filter(function (p) { return !p.activo; }).length;
        const agotados = productos.filter(function (p) { return p.stock === 0; }).length;

        document.getElementById("productos-contador").textContent =
            productos.length + " productos  ·  inactivos: " + inactivos +
            "  ·  agotados: " + agotados;

        llenarCategorias();

        if (productos.length === 0) {
            mensajeEnTabla(cuerpo, columnas, "Todavía no hay productos.");
            return;
        }

        cuerpo.textContent = "";

        productos.forEach(function (producto) {
            const fila = document.createElement("tr");

            if (!producto.activo) {
                fila.className = "fila-inactiva";
            }

            const foto = crear("img", "miniatura-producto");
            foto.src = producto.imagen_url;
            foto.alt = producto.nombre;
            foto.loading = "lazy";

            [
                foto,
                crear("span", "text-nowrap", producto.codigo),
                producto.nombre,
                producto.categoria,
                celdaPrecio(producto),
                producto.stock === 0 ? insignia("Agotado") : producto.stock,
                insignia(producto.activo ? "Activo" : "Inactivo")
            ].forEach(function (valor) {
                fila.appendChild(crearCelda(valor));
            });

            if (puedeEditarProductos) {
                fila.appendChild(crearCelda(accionesProducto(producto)));
            }

            cuerpo.appendChild(fila);
        });
    }

    // Con oferta se ve el precio de oferta y, al lado, el normal tachado
    function celdaPrecio(producto) {
        if (producto.precio_oferta === null) {
            return rgeFormatearPrecio(producto.precio);
        }

        const caja = crear("span", "text-nowrap", rgeFormatearPrecio(producto.precio_oferta) + " ");
        caja.appendChild(crear("del", "text-secondary small", rgeFormatearPrecio(producto.precio)));
        return caja;
    }

    function accionesProducto(producto) {
        const grupo = crear("div", "d-flex gap-1 flex-nowrap");

        const editar = crear("button", "btn btn-sm btn-outline-dark", "Editar");
        editar.type = "button";
        editar.addEventListener("click", function () {
            abrirEdicion(producto);
        });

        const estado = crear("button",
            "btn btn-sm " + (producto.activo ? "btn-outline-danger" : "btn-outline-success"),
            producto.activo ? "Desactivar" : "Activar");
        estado.type = "button";
        estado.addEventListener("click", function () {
            cambiarActivo(producto, estado);
        });

        grupo.appendChild(editar);
        grupo.appendChild(estado);
        return grupo;
    }


// ---------------- Formulario de producto: nuevo ----------------
// El mismo modal sirve para crear y para editar
    function abrirNuevoProducto() {
        productoEditado = null;
        formProducto.reset();
        limpiarErroresProducto();

        document.getElementById("producto-titulo").textContent = "Nuevo producto";
        document.getElementById("prod-categoria").disabled = false;
        document.getElementById("prod-tallas").hidden = false;
        document.getElementById("prod-foto-ayuda-editar").hidden = true;

        mostrarVistaPrevia(null);
        dibujarTallas();
        modalProducto.show();
    }


// ---------------- Formulario de producto: editar ----------------
// La categoria no se cambia (de ella sale el codigo) y las tallas
// se manejan en la pestana Inventario, por eso aqui se esconden
    function abrirEdicion(producto) {
        productoEditado = producto;
        formProducto.reset();
        limpiarErroresProducto();

        document.getElementById("producto-titulo").textContent = "Editar " + producto.codigo;
        escribirCampo("prod-categoria", producto.categoria_slug);
        document.getElementById("prod-categoria").disabled = true;
        escribirCampo("prod-nombre", producto.nombre);
        escribirCampo("prod-descripcion", producto.descripcion);
        escribirCampo("prod-precio", producto.precio.toFixed(2));
        escribirCampo("prod-oferta",
            producto.precio_oferta === null ? "" : producto.precio_oferta.toFixed(2));
        escribirCampo("prod-genero", producto.genero);
        escribirCampo("prod-material", producto.material);
        document.getElementById("prod-destacado").checked = producto.destacado;

        document.getElementById("prod-tallas").hidden = true;
        document.getElementById("prod-tallas-campos").textContent = "";   // al editar no se envian
        document.getElementById("prod-foto-ayuda-editar").hidden = false;

        mostrarVistaPrevia(producto.imagen_url);
        modalProducto.show();
    }


// ---------------- Menu de categorias ----------------
// Se llena una sola vez con lo que mando la API
    function llenarCategorias() {
        const select = document.getElementById("prod-categoria");

        if (!select || select.options.length > 0) {
            return;
        }

        datosProductos.categorias.forEach(function (categoria) {
            const opcion = crear("option", "", categoria.nombre);
            opcion.value = categoria.slug;
            select.appendChild(opcion);
        });
    }


// ---------------- Casillas de stock por talla ----------------
// Los accesorios solo usan talla unica (U); la ropa, todas menos la U.
// Una casilla vacia significa que esa talla no se vende
    function dibujarTallas() {
        const contenedor = document.getElementById("prod-tallas-campos");
        const esAccesorio = valorCampo("prod-categoria") === "accesorios";

        contenedor.textContent = "";

        datosProductos.tallas.forEach(function (talla) {
            if (esAccesorio !== (talla === "U")) {
                return;
            }

            const columna = crear("div", "col");
            const etiqueta = crear("label", "form-label small fw-bold mb-1", talla);
            const campo = crear("input", "form-control");

            campo.type = "number";
            campo.id = "prod-stock-" + talla;
            campo.name = "stock_" + talla;
            campo.min = "0";
            campo.max = "1000";
            campo.placeholder = "-";
            etiqueta.htmlFor = campo.id;

            columna.appendChild(etiqueta);
            columna.appendChild(campo);
            columna.appendChild(crear("div", "invalid-feedback"));
            contenedor.appendChild(columna);
        });
    }


// ---------------- Vista previa de la foto ----------------
// Aqui se revisa el tipo y el peso solo para avisar antes de subir;
// el servidor igual vuelve a revisar todo
    function vistaPreviaFoto() {
        const campo = document.getElementById("prod-foto");
        const archivo = campo.files[0];

        limpiarError(campo);

        if (!archivo) {
            mostrarVistaPrevia(productoEditado ? productoEditado.imagen_url : null);
            return;
        }

        if (["image/jpeg", "image/png", "image/webp"].indexOf(archivo.type) === -1) {
            campo.value = "";
            mostrarError(campo, "La foto debe ser JPG, PNG o WebP");
            return;
        }

        if (archivo.size > 5 * 1024 * 1024) {
            campo.value = "";
            mostrarError(campo, "La foto no puede pesar más de 5 MB");
            return;
        }

        mostrarVistaPrevia(URL.createObjectURL(archivo));
    }

    function mostrarVistaPrevia(direccion) {
        const vista = document.getElementById("prod-foto-vista");

        if (vista.src.startsWith("blob:")) {
            URL.revokeObjectURL(vista.src);   // libera la memoria de la vista anterior
        }

        if (direccion) {
            vista.src = direccion;
            vista.hidden = false;
        } else {
            vista.removeAttribute("src");
            vista.hidden = true;
        }
    }


// ---------------- Guardar (crear o editar) ----------------
// Va como FormData y no como JSON porque lleva la foto. Cada campo
// del formulario se llama igual que en la API
    async function guardarProducto(evento) {
        evento.preventDefault();
        limpiarErroresProducto();

        const boton = document.getElementById("btn-guardar-producto");
        const ruta = productoEditado
            ? "/productos/gestion/" + encodeURIComponent(productoEditado.codigo)
            : "/productos/gestion/nuevo";

        boton.disabled = true;
        boton.textContent = "Guardando...";

        try {
            const respuesta = await rgeApi(ruta, {
                method: "POST",
                body: new FormData(formProducto)
            });
            rgeNotificar(respuesta.mensaje + ": " + respuesta.codigo, "exito");
            modalProducto.hide();
            await Promise.all([cargarProductos(), cargarInventario(), cargarResumen()]);

        } catch (error) {
            mostrarErrorProducto(error);

        } finally {
            boton.disabled = false;
            boton.textContent = "Guardar";
        }
    }

    // El servidor dice en que campo esta el error y se pinta ese campo
    function mostrarErrorProducto(error) {
        if (error.campo === "tallas") {
            const aviso = document.getElementById("prod-tallas-aviso");
            aviso.textContent = error.mensaje;
            aviso.hidden = false;
            return;
        }

        const campo = error.campo ? formProducto.elements.namedItem(error.campo) : null;

        if (campo) {
            mostrarError(campo, error.mensaje);
            campo.focus();
        } else {
            rgeNotificar(error.mensaje, "aviso");
        }
    }

    function limpiarErroresProducto() {
        formProducto.querySelectorAll(".is-invalid").forEach(limpiarError);

        const aviso = document.getElementById("prod-tallas-aviso");
        aviso.textContent = "";
        aviso.hidden = true;
    }


// ---------------- Activar o desactivar ----------------
// Desactivar lo saca de la tienda pero no lo borra: los pedidos viejos lo necesitan
    async function cambiarActivo(producto, boton) {
        const activar = !producto.activo;

        if (!activar && !window.confirm("¿Desactivar " + producto.nombre +
                "? Dejará de verse en la tienda, pero no se borra.")) {
            return;
        }

        boton.disabled = true;

        try {
            const respuesta = await rgeApi(
                "/productos/gestion/" + encodeURIComponent(producto.codigo) + "/activo", {
                    method: "PATCH",
                    cuerpo: { activo: activar }
                });
            rgeNotificar(respuesta.mensaje + ": " + producto.codigo, "exito");
            await Promise.all([cargarProductos(), cargarInventario(), cargarResumen()]);

        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            boton.disabled = false;
        }
    }


// ---------------- Inventario por talla ----------------
// Las 72 combinaciones. Amarillo las criticas y rojo las agotadas
    async function cargarInventario() {
        const tabla = document.getElementById("tabla-inventario");
        const cuerpo = tabla.querySelector("tbody");
        const columnas = tabla.querySelectorAll("thead th").length;
        const filtro = valorCampo("filtro-inventario");

        mensajeEnTabla(cuerpo, columnas, "Cargando...");

        let datos;

        try {
            datos = await rgeApi("/productos/inventario");
        } catch (error) {
            mensajeEnTabla(cuerpo, columnas, error.mensaje);
            return;
        }

        let filas = datos.inventario;

        if (filtro === "criticos") {
            filas = filas.filter(function (f) { return f.critico; });
        } else if (filtro === "agotados") {
            filas = filas.filter(function (f) { return f.agotado; });
        }

        llenarSelectTallas(datos.inventario);

        document.getElementById("inventario-contador").textContent =
            datos.total + " combinaciones  ·  " + datos.criticos + " en nivel crítico  ·  " +
            datos.agotados + " agotadas";

        if (filas.length === 0) {
            mensajeEnTabla(cuerpo, columnas, "No hay registros con ese filtro.");
            return;
        }

        cuerpo.textContent = "";

        filas.forEach(function (registro) {
            const fila = document.createElement("tr");

            if (registro.agotado) {
                fila.className = "table-danger";
            } else if (registro.critico) {
                fila.className = "table-warning";
            }

            [
                registro.codigo,
                registro.nombre,
                registro.categoria,
                registro.talla,
                registro.stock,
                registro.stock_minimo,
                registro.agotado ? "Agotado" : (registro.critico ? "Crítico" : "Normal")
            ].forEach(function (valor) {
                fila.appendChild(crearCelda(valor));
            });

            if (puedeGestionar) {
                const boton = crear("button", "btn btn-sm btn-outline-dark", "Reponer");
                boton.type = "button";
                boton.addEventListener("click", function () {
                    prepararReposicion(registro);
                });
                fila.appendChild(crearCelda(boton));
            }

            cuerpo.appendChild(fila);
        });
    }


// ---------------- Llenar el menu de tallas del formulario ----------------
    function llenarSelectTallas(inventario) {
        const select = document.getElementById("reponer-talla");

        if (!select || select.options.length > 1) {
            return;
        }

        const vistas = [];

        inventario.forEach(function (registro) {
            if (vistas.indexOf(registro.talla) === -1) {
                vistas.push(registro.talla);
            }
        });

        vistas.forEach(function (talla) {
            const opcion = document.createElement("option");
            opcion.value = talla;
            opcion.textContent = talla;
            select.appendChild(opcion);
        });
    }


// ---------------- Rellenar el formulario al pulsar Reponer ----------------
    function prepararReposicion(registro) {
        escribirCampo("reponer-codigo", registro.codigo);
        escribirCampo("reponer-talla", registro.talla);
        escribirCampo("reponer-cantidad", "10");

        const aviso = document.getElementById("reponer-aviso");
        aviso.textContent = registro.nombre + " talla " + registro.talla +
                            " tiene " + registro.stock + " unidades";
        aviso.className = "small mt-3 mb-0 text-secondary";

        formReponer.scrollIntoView({ behavior: "smooth", block: "center" });
    }


// ---------------- Reponer stock ----------------
// Llama a la API, que a su vez llama al procedimiento sp_reponer_stock
    async function reponerStock(evento) {
        evento.preventDefault();

        const aviso = document.getElementById("reponer-aviso");
        const boton = formReponer.querySelector('button[type="submit"]');

        boton.disabled = true;
        boton.textContent = "Reponiendo...";

        try {
            const respuesta = await rgeApi("/productos/reponer", {
                cuerpo: {
                    codigo_producto: valorCampo("reponer-codigo").toUpperCase(),
                    codigo_talla: valorCampo("reponer-talla"),
                    cantidad: parseInt(valorCampo("reponer-cantidad"), 10)
                }
            });

            const p = respuesta.producto;
            aviso.textContent = p.nombre + " talla " + p.talla + " quedó en " + p.stock + " unidades";
            aviso.className = "small mt-3 mb-0 text-success fw-bold";
            rgeNotificar("Stock repuesto correctamente", "exito");

            await Promise.all([cargarInventario(), cargarProductos(), cargarResumen()]);

        } catch (error) {
            aviso.textContent = error.mensaje;
            aviso.className = "small mt-3 mb-0 text-danger fw-bold";
            rgeNotificar(error.mensaje, "aviso");

        } finally {
            boton.disabled = false;
            boton.textContent = "Reponer stock";
        }
    }


// ---------------- Tabla de pedidos ----------------
// El codigo abre el comprobante. Con nivel 2 o mas, cada pedido trae
// un menu con los estados a los que puede pasar (segun Pedido.TRANSICIONES)
    async function cargarPedidos() {
        const tabla = document.getElementById("tabla-pedidos");
        const cuerpo = tabla.querySelector("tbody");
        const columnas = tabla.querySelectorAll("thead th").length;

        mensajeEnTabla(cuerpo, columnas, "Cargando...");

        let datos;

        try {
            datos = await rgeApi("/pedidos/todos");
        } catch (error) {
            mensajeEnTabla(cuerpo, columnas, error.mensaje);
            return;
        }

        if (datos.pedidos.length === 0) {
            mensajeEnTabla(cuerpo, columnas, "Todavía no hay pedidos.");
            return;
        }

        cuerpo.textContent = "";

        datos.pedidos.forEach(function (pedido) {
            const fila = document.createElement("tr");

            const enlace = crear("a", "fw-bold", pedido.codigo_pedido);
            enlace.href = panel.dataset.comprobante.replace(
                "CODIGO", encodeURIComponent(pedido.codigo_pedido));

            fila.appendChild(crearCelda(enlace));
            fila.appendChild(crearCelda(pedido.cliente));
            fila.appendChild(crearCelda(formatearFecha(pedido.fecha_pedido)));
            fila.appendChild(crearCelda(rgeFormatearPrecio(pedido.total)));
            fila.appendChild(crearCelda(insignia(pedido.estado)));

            if (puedeGestionar) {
                fila.appendChild(crearCelda(controlEstado(pedido)));
            }

            cuerpo.appendChild(fila);
        });
    }

    function controlEstado(pedido) {
        const siguientes = transiciones[pedido.estado] || [];

        if (siguientes.length === 0) {
            return crear("span", "text-secondary small", "Estado final");
        }

        const grupo = crear("div", "input-group input-group-sm flex-nowrap");
        const select = crear("select", "form-select");
        select.setAttribute("aria-label", "Nuevo estado de " + pedido.codigo_pedido);

        siguientes.forEach(function (estado) {
            const opcion = crear("option", "", estado);
            opcion.value = estado;
            select.appendChild(opcion);
        });

        const boton = crear("button", "btn btn-dark", "Cambiar");
        boton.type = "button";
        boton.addEventListener("click", function () {
            cambiarEstado(pedido.codigo_pedido, select.value, boton);
        });

        grupo.appendChild(select);
        grupo.appendChild(boton);
        return grupo;
    }


// ---------------- Cambiar el estado de un pedido ----------------
// La base vuelve a validar la transicion (sp_cambiar_estado_pedido):
// si no esta permitida, responde 409 con su propio mensaje
    async function cambiarEstado(codigo, nuevoEstado, boton) {
        boton.disabled = true;

        try {
            await rgeApi("/pedidos/" + encodeURIComponent(codigo) + "/estado", {
                method: "PATCH",
                cuerpo: { estado: nuevoEstado }
            });
            rgeNotificar(codigo + " pasó a " + nuevoEstado, "exito");
            await Promise.all([cargarPedidos(), cargarResumen(), cargarInventario()]);

        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
            boton.disabled = false;
        }
    }


// ---------------- Tabla de mensajes de contacto ----------------
// Los pendientes van en negrita. Al pulsar una fila se abre el mensaje
    async function cargarMensajes() {
        const tabla = document.getElementById("tabla-mensajes");
        const cuerpo = tabla.querySelector("tbody");
        const columnas = tabla.querySelectorAll("thead th").length;

        mensajeEnTabla(cuerpo, columnas, "Cargando...");

        let datos;

        try {
            datos = await rgeApi("/contacto/mensajes");
        } catch (error) {
            mensajeEnTabla(cuerpo, columnas, error.mensaje);
            return;
        }

        if (datos.mensajes.length === 0) {
            mensajeEnTabla(cuerpo, columnas, "No hay mensajes recibidos.");
            return;
        }

        cuerpo.textContent = "";

        datos.mensajes.forEach(function (mensaje) {
            const fila = document.createElement("tr");
            fila.className = "fila-clicable" + (mensaje.estado === "Pendiente" ? " fw-bold" : "");
            fila.title = "Ver el mensaje completo";

            [
                formatearFecha(mensaje.fecha_envio),
                mensaje.nombre,
                mensaje.email,
                mensaje.ciudad,
                mensaje.asunto,
                insignia(mensaje.estado)
            ].forEach(function (valor) {
                fila.appendChild(crearCelda(valor));
            });

            fila.addEventListener("click", function () {
                abrirMensaje(mensaje);
            });

            cuerpo.appendChild(fila);
        });
    }


// ---------------- Ventana con el mensaje completo ----------------
// Todo con textContent: el mensaje lo escribio cualquier visitante
    function abrirMensaje(mensaje) {
        mensajeAbierto = mensaje;

        document.getElementById("mensaje-asunto").textContent = mensaje.asunto;
        document.getElementById("mensaje-nombre").textContent = mensaje.nombre;
        document.getElementById("mensaje-email").textContent = mensaje.email;
        document.getElementById("mensaje-ciudad").textContent = mensaje.ciudad;
        document.getElementById("mensaje-fecha").textContent = formatearFecha(mensaje.fecha_envio);

        const estado = document.getElementById("mensaje-estado");
        estado.textContent = "";
        estado.appendChild(insignia(mensaje.estado));

        document.getElementById("mensaje-texto").textContent = mensaje.descripcion;

        document.getElementById("mensaje-responder").href = "mailto:" + encodeURIComponent(mensaje.email) +
            "?subject=" + encodeURIComponent("Re: " + mensaje.asunto + " - Red Goat Eyes");

        // Un respondido ya esta leido: segun el estado se apagan los botones
        document.getElementById("btn-marcar-leido").disabled = mensaje.estado !== "Pendiente";
        document.getElementById("btn-marcar-respondido").disabled = mensaje.estado === "Respondido";

        modalMensaje.show();
    }


// ---------------- Marcar el mensaje abierto ----------------
    async function marcarMensaje(accion) {
        if (!mensajeAbierto) {
            return;
        }

        try {
            await rgeApi("/contacto/mensajes/" + mensajeAbierto.id_mensaje, {
                method: "PATCH",
                cuerpo: { accion: accion }
            });
            rgeNotificar(accion === "leido" ? "Mensaje marcado como leído"
                                            : "Mensaje marcado como respondido", "exito");
            modalMensaje.hide();
            await Promise.all([cargarMensajes(), cargarResumen()]);

        } catch (error) {
            rgeNotificar(error.mensaje, "aviso");
        }
    }


// ---------------- Funcion generica para llenar tablas ----------------
// Recibe la tabla, la ruta de la API y como convertir cada registro en fila
    async function llenar(idTabla, ruta, campo, transformar) {
        const tabla = document.getElementById(idTabla);
        const cuerpo = tabla.querySelector("tbody");
        const columnas = tabla.querySelectorAll("thead th").length;

        mensajeEnTabla(cuerpo, columnas, "Cargando...");

        let datos;

        try {
            datos = await rgeApi(ruta);
        } catch (error) {
            mensajeEnTabla(cuerpo, columnas, error.mensaje);
            return;
        }

        const filas = datos[campo] || [];

        if (filas.length === 0) {
            mensajeEnTabla(cuerpo, columnas, "No hay registros para mostrar.");
            return;
        }

        cuerpo.textContent = "";

        filas.forEach(function (registro) {
            const fila = document.createElement("tr");

            transformar(registro).forEach(function (valor) {
                fila.appendChild(crearCelda(valor));
            });

            cuerpo.appendChild(fila);
        });
    }


// ---------------- Ayudantes ----------------
    function crear(etiqueta, clases, texto) {
        const elemento = document.createElement(etiqueta);
        if (clases) {
            elemento.className = clases;
        }
        if (texto !== undefined && texto !== null) {
            elemento.textContent = texto;
        }
        return elemento;
    }

    // Una celda acepta texto o un elemento ya armado (enlace, boton, insignia)
    function crearCelda(valor) {
        const celda = document.createElement("td");

        if (valor instanceof Node) {
            celda.appendChild(valor);
        } else {
            celda.textContent = valor === null || valor === undefined ? "-" : valor;
        }
        return celda;
    }

    // Etiqueta de color para cada estado (pedido, mensaje o producto)
    function insignia(estado) {
        const colores = {
            "Pendiente": "text-bg-warning",
            "Pagado": "text-bg-info",
            "En preparacion": "text-bg-primary",
            "Enviado": "text-bg-dark",
            "Entregado": "text-bg-success",
            "Cancelado": "text-bg-secondary",
            "Leido": "text-bg-secondary",
            "Respondido": "text-bg-success",
            "Disponible": "text-bg-success",
            "Agotado": "text-bg-danger",
            "Activo": "text-bg-success",
            "Inactivo": "text-bg-secondary"
        };
        return crear("span", "badge " + (colores[estado] || "text-bg-light"), estado);
    }

    function mensajeEnTabla(cuerpo, columnas, texto) {
        cuerpo.textContent = "";

        const fila = document.createElement("tr");
        const celda = crear("td", "text-center text-secondary py-4", texto);
        celda.colSpan = columnas;

        fila.appendChild(celda);
        cuerpo.appendChild(fila);
    }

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

    function valorCampo(id) {
        const elemento = document.getElementById(id);
        return elemento ? elemento.value.trim() : "";
    }

    function escribirCampo(id, valor) {
        const elemento = document.getElementById(id);
        if (elemento) {
            elemento.value = valor;
        }
    }

    function formatearFecha(valor) {
        if (!valor) {
            return "-";
        }

        const fecha = new Date(valor);

        if (isNaN(fecha.getTime())) {
            return valor;
        }

        return fecha.toLocaleDateString("es-EC", {
            year: "numeric", month: "2-digit", day: "2-digit"
        });
    }

});
