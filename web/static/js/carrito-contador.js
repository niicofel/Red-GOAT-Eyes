// ============================================================
// CARRITO-CONTADOR.JS
// Lo carga base.html en todas las paginas. Aqui vive lo compartido:
// hablar con la API, la sesion, el carrito y las notificaciones.
// Los demas archivos usan las funciones que estan aqui.
// ============================================================
// ---------------- Constantes del sistema ----------------
// RGE_API es la direccion base de la API. Todo cuelga de /api
const RGE_CLAVE_CARRITO = "rge_carrito";
const RGE_CLAVE_PEDIDO  = "rge_ultimo_pedido";
const RGE_API = "/api";
const RGE_IVA = 0.15;

let rgeSesionActual = null;
let rgeCatalogoCache = null;


// ---------------- Token CSRF ----------------
// Django rechaza (403) cualquier POST, PATCH o DELETE que no traiga este
// token. Se lee de la cookie csrftoken, que Django deja al cargar la pagina.
// Si no estuviera, se usa la etiqueta <meta name="csrf-token"> de base.html.
function rgeTokenCsrf() {
    const galleta = document.cookie.split("; ").find(function (parte) {
        return parte.startsWith("csrftoken=");
    });

    if (galleta) {
        return decodeURIComponent(galleta.substring("csrftoken=".length));
    }

    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
}


// ---------------- Hablar con la API ----------------
// Envuelve fetch: arma el JSON, pone el token CSRF y si algo falla
// lanza un error con codigo y mensaje
async function rgeApi(ruta, opciones) {
    const config = Object.assign({
        credentials: "same-origin",
        headers: { "Accept": "application/json" }
    }, opciones || {});

    if (config.cuerpo !== undefined) {
        config.method = config.method || "POST";
        config.headers["Content-Type"] = "application/json";
        config.body = JSON.stringify(config.cuerpo);
        delete config.cuerpo;
    }

    const metodo = (config.method || "GET").toUpperCase();

    if (metodo !== "GET" && metodo !== "HEAD") {
        config.headers["X-CSRFToken"] = rgeTokenCsrf();
    }

    let respuesta;

    try {
        respuesta = await fetch(RGE_API + ruta, config);
    } catch (error) {
        throw {
            codigo: "SIN_CONEXION",
            estado: 0,
            mensaje: "No se pudo conectar con el servidor. Revisa tu conexion e intenta de nuevo."
        };
    }

    let datos = null;

    try {
        datos = await respuesta.json();
    } catch (error) {
        datos = null;
    }

    if (!respuesta.ok) {
        throw {
            codigo: (datos && datos.error) || "ERROR",
            estado: respuesta.status,
            mensaje: (datos && datos.mensaje) || "Ocurrio un error inesperado",
            campo: datos && datos.campo
        };
    }

    return datos;
}


// ---------------- Leer y guardar el carrito ----------------
// El carrito vive en localStorage, o sea en el navegador del usuario
function rgeLeerCarrito() {
    try {
        const datos = localStorage.getItem(RGE_CLAVE_CARRITO);
        const carrito = datos ? JSON.parse(datos) : [];
        return Array.isArray(carrito) ? carrito : [];
    } catch (error) {
        console.error("No se pudo leer el carrito:", error);
        return [];
    }
}

function rgeGuardarCarrito(carrito) {
    try {
        localStorage.setItem(RGE_CLAVE_CARRITO, JSON.stringify(carrito));
        rgeActualizarContador();
    } catch (error) {
        console.error("No se pudo guardar el carrito:", error);
    }
}

function rgeVaciarCarrito() {
    localStorage.removeItem(RGE_CLAVE_CARRITO);
    rgeActualizarContador();
}


// ---------------- Contador del icono del carrito ----------------
function rgeContarUnidades() {
    return rgeLeerCarrito().reduce(function (suma, item) {
        return suma + item.cantidad;
    }, 0);
}

function rgeActualizarContador() {
    const contador = document.getElementById("carrito-contador");

    if (!contador) {
        return;
    }

    const total = rgeContarUnidades();
    contador.textContent = total;
    contador.style.display = total > 0 ? "flex" : "none";
}


// ---------------- Catalogo en memoria ----------------
// Se pide una sola vez por pagina y se guarda para no repetir la peticion
async function rgeCatalogo() {
    if (rgeCatalogoCache) {
        return rgeCatalogoCache;
    }

    const datos = await rgeApi("/productos");
    rgeCatalogoCache = datos.productos;
    return rgeCatalogoCache;
}

async function rgeBuscarPorCodigo(codigo) {
    const catalogo = await rgeCatalogo();

    return catalogo.find(function (producto) {
        return producto.codigo === codigo;
    }) || null;
}


// ---------------- Actualizar precios del carrito ----------------
// Refresca nombre y precio desde la API, por si cambiaron
async function rgeSincronizarCarrito() {
    const carrito = rgeLeerCarrito();

    if (carrito.length === 0) {
        return [];
    }

    let catalogo;

    try {
        catalogo = await rgeCatalogo();
    } catch (error) {
        return carrito;
    }

    const vigentes = [];

    carrito.forEach(function (item) {
        const real = catalogo.find(function (producto) {
            return producto.codigo === item.codigo;
        });

        if (!real) {
            return;
        }


        item.nombre = real.nombre;
        item.precio = real.precio_final;

        if (item.cantidad > 0) {
            vigentes.push(item);
        }

    });

    rgeGuardarCarrito(vigentes);
    return vigentes;
}


// ---------------- Sesion del usuario ----------------
// Pregunta al servidor quien esta conectado. El menu del usuario ya
// viene armado desde base.html; esto lo usan las paginas que necesitan
// saber la sesion en JavaScript (carrito, pago, panel...)
async function rgeCargarSesion() {
    try {
        const datos = await rgeApi("/auth/sesion");
        rgeSesionActual = datos.autenticado ? datos.usuario : null;
    } catch (error) {
        rgeSesionActual = null;
    }

    return rgeSesionActual;
}

function rgeLeerSesion() {
    return rgeSesionActual;
}

function rgeHaySesion() {
    return rgeSesionActual !== null;
}

function rgeEsAdministrador() {
    return rgeSesionActual !== null && rgeSesionActual.rol === "administrador";
}

async function rgeCerrarSesion() {
    try {
        await rgeApi("/auth/logout", { method: "POST" });
    } catch (error) {
        console.error("No se pudo cerrar la sesion:", error);
    }

    rgeSesionActual = null;
}


// ---------------- Boton de cerrar sesion ----------------
// El menu del usuario lo arma el servidor (base.html) segun la sesion;
// aqui solo se conecta el boton de salir. Despues vuelve a la portada.
function rgeIniciarSalir() {
    const salir = document.getElementById("btn-salir");

    if (!salir) {
        return;
    }

    salir.addEventListener("click", async function () {
        await rgeCerrarSesion();
        rgeNotificar("Sesion cerrada", "aviso");

        setTimeout(function () {
            window.location.href = "/";
        }, 900);
    });
}


// ---------------- Formato de precios y totales ----------------
// rgeCalcularTotales es un respaldo; lo normal es pedirlos al servidor
function rgeFormatearPrecio(valor) {
    return "$" + Number(valor).toFixed(2);
}

function rgeCalcularTotales(carrito) {
    const subtotal = carrito.reduce(function (suma, item) {
        return suma + (item.precio * item.cantidad);
    }, 0);

    const iva = subtotal * RGE_IVA;

    return {
        subtotal: subtotal,
        iva: iva,
        total: subtotal + iva
    };
}

async function rgeCalcularTotalesServidor(carrito) {
    const items = carrito.map(function (item) {
        return {
            id_producto_talla: item.id_producto_talla,
            cantidad: item.cantidad
        };
    });

    return await rgeApi("/pedidos/calcular", { cuerpo: { items: items } });
}


// ---------------- Validacion de correo ----------------
const RGE_REGEX_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function rgeEmailValido(email) {
    return RGE_REGEX_EMAIL.test(String(email).trim());
}


// ---------------- Notificacion flotante ----------------
// El mensajito que aparece arriba y se va solo a los 2.6 segundos
function rgeNotificar(mensaje, tipo) {
    const anterior = document.querySelector(".notificacion");

    if (anterior) {
        anterior.remove();
    }

    const aviso = document.createElement("div");
    aviso.className = "notificacion " + (tipo || "exito");
    aviso.textContent = mensaje;
    document.body.appendChild(aviso);

    requestAnimationFrame(function () {
        aviso.classList.add("visible");
    });

    setTimeout(function () {
        aviso.classList.remove("visible");
        setTimeout(function () {
            aviso.remove();
        }, 300);
    }, 2600);
}


// ---------------- Arranque ----------------
// Se ejecuta cuando el HTML termino de cargar
document.addEventListener("DOMContentLoaded", function () {
    rgeActualizarContador();
    rgeIniciarSalir();
});
