# Red Goat Eyes

Tienda en línea de ropa urbana hecha en Quito: hoodies, pantalones y accesorios.

Nació como Proyecto Integrador de Segundo Nivel en la PUCE TEC (Base de Datos I,
Programación Orientada a Objetos y Desarrollo Web Frontend UX/UI) y hoy es un
proyecto personal: corre completo en Docker, con Django y PostgreSQL.

---

## Qué hace

**El cliente** navega el catálogo por categoría, abre la ficha de cada prenda,
elige su talla viendo las unidades disponibles, paga y recibe el recibo en PDF
por correo. También puede escribir a la tienda desde el formulario de contacto.

**El administrador**, desde el panel:

| Pestaña | Qué puede hacer | Nivel |
|---|---|---|
| Reportes | Indicadores, ventas por categoría y ranking de clientes | 1 |
| Productos | Ver todos, también inactivos y agotados | 1 |
| | Crear, editar (con foto) y activar o desactivar | 3 |
| Inventario | Stock de cada talla, con alertas de nivel crítico | 1 |
| | Reponer stock (queda en la auditoría) | 2 |
| Pedidos | Ver todos y abrir el comprobante | 1 |
| | Cambiar el estado (Pagado → En preparación → Enviado → Entregado) | 2 |
| Mensajes | Leer los mensajes de contacto y marcarlos como leídos o respondidos | 1 |

---

## Tecnologías

| Capa | Herramientas |
|---|---|
| Páginas | Django 6 con plantillas Jinja2, Bootstrap 5.3 y JavaScript sin frameworks |
| Lógica | Python 3.14, psycopg 3, bcrypt, fpdf2 (recibos PDF), Pillow (fotos) |
| Datos | PostgreSQL 18: procedimientos, triggers, vistas y 7 roles con permisos |
| Servidor | gunicorn + WhiteNoise en producción, `runserver` en desarrollo |
| Todo junto | Docker Compose |

---

## Puesta en marcha (la primera vez)

**Necesitas:** Docker Desktop y Git.

1. **Clona el proyecto** y entra a la carpeta.
2. **Crea tu `.env`** copiando la plantilla:
   ```powershell
   Copy-Item .env.example .env
   ```
3. **Llena el `.env`.** Para cada contraseña de la base y de pgAdmin, genera una clave fuerte:
   ```powershell
   [Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
   ```
   - `RGE_ADMIN_EMAIL` y `RGE_ADMIN_PASSWORD`: tu cuenta de administrador de la tienda.
     La contraseña va entre comillas simples si lleva símbolos.
   - `SMTP_USUARIO` y `SMTP_CLAVE`: tu Gmail y una **contraseña de aplicación** de Google
     (Cuenta de Google → Seguridad → Verificación en 2 pasos → Contraseñas de aplicación).
   - `DJANGO_SECRET_KEY`: otra clave generada con el mismo comando.
4. **Levanta todo:**
   ```powershell
   docker compose up -d --build
   ```
   La primera vez, PostgreSQL ejecuta los scripts de `database/init/`: crea las tablas,
   carga los 24 productos y crea tu administrador.
5. **Entra** a http://localhost:8005 y luego a **Iniciar sesión** con tu administrador.

> Las claves de la base y del administrador solo se leen cuando la base se crea.
> Si las cambias después, hay que crear la base de nuevo (ver *Problemas comunes*).

---

## Los dos modos

| Modo | Comando | Qué usa |
|---|---|---|
| **Desarrollo** (el de todos los días) | `docker compose up -d` | `runserver`, que se recarga al guardar; `DEBUG=True`; tu carpeta `web/` montada |
| **Producción** | `docker compose -f compose.yaml up -d --build` | gunicorn (3 procesos), `DEBUG=False`, WhiteNoise y el código dentro de la imagen |

`compose.yaml` es la configuración de producción. `compose.override.yaml` la cambia a
desarrollo y Docker lo lee solo cuando no le pasas `-f`.

En producción el código vive en la imagen: si cambias algo, vuelve a correr el comando
con `--build`. Las fotos de `web/media/` se conservan siempre.

---

## Direcciones

| Qué | Dónde |
|---|---|
| La tienda | http://localhost:8005 |
| El panel | http://localhost:8005/panel/ |
| pgAdmin | http://localhost:5050 (el servidor "Red Goat Eyes" ya está registrado; pide la clave de `postgres`) |
| PostgreSQL desde tu PC | `localhost:5433` |

La base y pgAdmin solo se abren desde tu PC. Para entrar a la tienda desde tu celular
por la red de tu casa, agrega la IP de tu PC a `DJANGO_ALLOWED_HOSTS` en el `.env`.

---

## Correos

- Al pagar, un trigger de PostgreSQL deja el recibo en la cola (`envio_correo`) y Django
  lo manda con el PDF adjunto desde tu Gmail.
- El servicio `correos` revisa la cola cada minuto y reintenta lo que no salió
  (por ejemplo, si no había internet). Un candado en la base evita que un recibo salga dos veces.
- Los mensajes del formulario de contacto también llegan a tu Gmail, con "Responder a"
  apuntando al cliente.

Para revisar la cola a mano:
```powershell
docker compose exec web python manage.py enviar_correos
```

---

## Respaldos

Cada respaldo son dos archivos en `respaldos/` (fuera de Git): la base completa
(`rge_AAAA-MM-DD_HHMM.dump`) y las fotos subidas (`..._fotos.tgz`). La base se copia
con `rge_respaldo`, un rol que solo puede leer.

| Qué | Comando |
|---|---|
| Hacer un respaldo | `docker compose run --rm respaldo` |
| Ver los respaldos | `docker compose run --rm respaldo listar` |
| Volver a un respaldo | ver abajo |

**Para restaurar** (reemplaza toda la base; pide escribir SI):
```powershell
docker compose stop web correos
docker compose run --rm respaldo restaurar rge_AAAA-MM-DD_HHMM
docker compose start web correos
```

**Respaldo automático todos los días a las 23:00**, con el Programador de tareas de
Windows. En PowerShell, cambiando la ruta por la de tu proyecto:
```powershell
$accion = New-ScheduledTaskAction -Execute "docker" -Argument "compose run --rm -T respaldo" -WorkingDirectory "C:\ruta\a\Red-GOAT-Eyes"
$diario = New-ScheduledTaskTrigger -Daily -At "23:00"
Register-ScheduledTask -TaskName "Red Goat Eyes - respaldo diario" -Action $accion -Trigger $diario
```
Docker Desktop tiene que estar abierto a esa hora.

**Regla 3-2-1:** copia los respaldos fuera de tu PC (USB o la nube). Un respaldo guardado
solo en el mismo disco no te protege si el disco falla. Guarda también tu `.env` en un
lugar seguro, como un gestor de contraseñas: no va dentro de los respaldos.

---

## Pruebas

Cinco pruebas automáticas, **416 comprobaciones** en total:

| Prueba | Qué revisa | Comprobaciones |
|---|---|---|
| `test_modelos.py` | Las clases del dominio (POO) | 83 |
| `prueba_integracion.py` | Registro, compra, precios e IVA contra la base real | 18 |
| `prueba_api.py` | Las rutas `/api/...`, permisos y errores | 133 |
| `prueba_productos.py` | Crear y editar productos, fotos y permisos | 89 |
| `prueba_paginas.py` | Las páginas, el panel y el modo producción | 93 |

```powershell
docker compose exec web python pruebas/prueba_paginas.py
```

Todo lo que escriben se deshace al final con ROLLBACK, pero PostgreSQL no devuelve los
números de sus contadores: cada vez que corren se saltan algunos números de pedido.

---

## Estructura

```
Red-GOAT-Eyes/
├── compose.yaml              Producción: db, web, correos, respaldo y pgadmin
├── compose.override.yaml     Desarrollo: runserver, DEBUG=True y web/ montada
├── .env.example              Plantilla del .env (las claves nunca van a Git)
├── database/
│   ├── init/                 Scripts que crean la base la primera vez (01 a 09)
│   ├── respaldo/             respaldo.sh: respaldar, listar y restaurar
│   ├── pgadmin/              servers.json: el servidor ya registrado en pgAdmin
│   └── diagramas/            Modelo entidad-relación y modelo relacional
├── respaldos/                Los respaldos (fuera de Git)
└── web/                      La aplicación Django
    ├── config/               settings.py, urls.py y el entorno de Jinja2
    ├── tienda/               Las páginas
    ├── api/                  La API en JSON (/api/...)
    ├── nucleo/               Modelos, repositorios y servicios
    ├── templates/            Plantillas Jinja2 con Bootstrap
    ├── static/               CSS, JavaScript e imágenes del catálogo
    ├── media/                Fotos subidas desde el panel (fuera de Git)
    └── pruebas/              Las 5 pruebas automáticas
```

**Cómo está armado:** cada petición pasa por una vista (página o API), que llama a un
**servicio** con las reglas de la tienda, que usa un **repositorio** para hablar con
PostgreSQL. Las reglas críticas viven también en la base: el stock, los precios, las
transiciones de estado y la auditoría las validan procedimientos y triggers, así que se
cumplen aunque alguien escriba directo en la base.

---

## La base de datos

| Script | Qué hace |
|---|---|
| `01_schema.sql` | 21 tablas con sus restricciones |
| `02_catalogos.sql` | Datos iniciales: categorías, tallas, ciudades y los 24 productos |
| `03_functions_triggers.sql` | Funciones y los 7 triggers (stock, auditoría, cola de correos) |
| `04_procedures.sql` | 4 procedimientos: registrar cliente y pedido, cambiar estado, reponer stock |
| `05_views_reportes.sql` | 6 vistas: catálogo público y reportes |
| `06_roles_permisos.sql` | 7 roles y sus permisos |
| `07_credenciales.sh` | Las contraseñas de los roles, tomadas del `.env` |
| `08_security_definer.sql` | Las funciones que corren con permisos del dueño |
| `09_administrador.sh` | Tu administrador, con los datos del `.env` |

| Rol | Para qué |
|---|---|
| `rge_flask` | La tienda: lee el catálogo, registra clientes y pedidos (el nombre viene de la versión Flask) |
| `rge_panel` | El panel: reportes, productos y mensajes |
| `rge_respaldo` | Los respaldos: solo lectura |

Los diagramas están en [`database/diagramas/`](database/diagramas/).

---

## Seguridad

- La aplicación **nunca** se conecta como superusuario: cada parte usa su propio rol con
  los permisos justos.
- Contraseñas con bcrypt de 12 rondas. Todas las claves viven en el `.env`, fuera de Git.
- Token CSRF en cada POST y PATCH; sesión firmada en una cookie `HttpOnly` y `SameSite=Lax`.
- Jinja2 escapa todo lo que se muestra y el JavaScript arma la página con `textContent`.
- Consultas parametrizadas; nunca se concatena SQL.
- Las fotos subidas se vuelven a guardar como WebP: se descartan archivos disfrazados y
  se borran los datos ocultos (EXIF), como la ubicación GPS.
- La tienda corre en Docker como un usuario sin privilegios.
- `python manage.py check --deploy` pasa sin avisos. Con un dominio y HTTPS, poner
  `DJANGO_HTTPS=True` activa las cookies solo cifradas, HSTS y la redirección a https.

---

## Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| `$'\r': command not found` al respaldar | `respaldo.sh` quedó con fin de línea CRLF. En VS Code, abajo a la derecha, cambia CRLF por **LF** y guarda |
| `no such service: respaldo` | `compose.yaml` no está guardado o le falta el servicio |
| `port is already allocated` en el 5050 | Otro pgAdmin (de otro proyecto) usa el puerto: apágalo |
| Django no se conecta después de cambiar claves en el `.env` | Las claves de la base solo se leen al crearla. Si todavía no tiene datos reales: `docker compose down`, `docker volume rm red-goat-eyes_pgdata` y `docker compose up -d` (si tu carpeta se llama distinto, el volumen también: búscalo con `docker volume ls`) |
| Una contraseña con `$` no funciona | Docker lee el `$` como variable: ponla entre comillas simples en el `.env` |
| Desde el celular sale *Bad Request (400)* | Falta la IP de tu PC en `DJANGO_ALLOWED_HOSTS` |
| En producción no se ve un cambio de código | El código está en la imagen: `docker compose -f compose.yaml up -d --build` |

---

## Autor

| Integrante | Instagram |
|---|---|
| Felipe Nicolás Campos Cisneros | [@niicofel](https://www.instagram.com/niicofel/) |

Quito, Ecuador
