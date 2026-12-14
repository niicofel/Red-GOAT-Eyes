// ============================================================
// VALIDACIONES.JS
// Solo en contacto.html. Valida el formulario y lo envia.
// Asuntos, ciudades, nombre y correo ya vienen en el HTML desde
// el servidor. El mensaje se guarda en la base y ademas se avisa
// por correo al administrador.
// ============================================================
document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById("contactForm");

    if (!form) {
        return;
    }

    const campos = {
        nombre: document.getElementById("nombre"),
        email: document.getElementById("email"),
        ciudad: document.getElementById("ciudad"),
        asunto: document.getElementById("asunto"),
        descripcion: document.getElementById("descripcion")
    };


// ---------------- Enviar el mensaje ----------------
// Si la API rechaza un campo, el error se muestra debajo de ese campo
    form.addEventListener("submit", async function (evento) {
        evento.preventDefault();

        if (!validarFormulario()) {
            return;
        }

        const boton = form.querySelector('button[type="submit"]');
        const textoOriginal = boton.textContent;
        boton.disabled = true;
        boton.textContent = "Enviando...";

        try {
            await rgeApi("/contacto", {
                cuerpo: {
                    nombre: campos.nombre.value.trim(),
                    email: campos.email.value.trim(),
                    asunto: campos.asunto.value,
                    id_ciudad: parseInt(campos.ciudad.value, 10),
                    descripcion: campos.descripcion.value.trim()
                }
            });

            rgeNotificar("Mensaje enviado con exito. Te responderemos pronto.", "exito");

            // reset() vuelve cada campo a su valor inicial: si habia sesion,
            // el nombre y el correo se quedan llenos
            form.reset();
            Object.values(campos).forEach(limpiarError);
            window.scrollTo({ top: 0, behavior: "smooth" });

        } catch (error) {
            // id_ciudad es el nombre que usa la API; en la pagina el campo se llama ciudad
            const campo = error.campo === "id_ciudad" ? "ciudad" : error.campo;

            if (campos[campo]) {
                mostrarError(campos[campo], error.mensaje);
            } else {
                rgeNotificar(error.mensaje, "aviso");
            }

        } finally {
            boton.disabled = false;
            boton.textContent = textoOriginal;
        }
    });


// ---------------- Validar los campos ----------------
    function validarFormulario() {
        let esValido = true;

        function revisar(elemento, condicion, mensaje) {
            if (condicion) {
                limpiarError(elemento);
            } else {
                mostrarError(elemento, mensaje);
                esValido = false;
            }
        }

        revisar(campos.nombre, campos.nombre.value.trim().length >= 3,
                "El nombre tiene que tener al menos 3 caracteres.");
        revisar(campos.email, rgeEmailValido(campos.email.value),
                "Ingrese un correo válido.");
        revisar(campos.ciudad, campos.ciudad.value !== "",
                "Seleccione una ciudad.");
        revisar(campos.asunto, campos.asunto.value !== "",
                "Seleccione un asunto.");
        revisar(campos.descripcion, campos.descripcion.value.trim().length >= 10,
                "Mensaje muy corto. Ingrese minimo 10 caracteres.");

        return esValido;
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
