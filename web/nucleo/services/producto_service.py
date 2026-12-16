# ============================================================
# PRODUCTO SERVICE
# Reglas del catalogo, el detalle, la reposicion de stock y la
# gestion de productos desde el panel (crear, editar, activar).
# ============================================================
from nucleo.repositories.producto_repository import ProductoRepository
from nucleo.services.foto_service import FotoService
from nucleo.utils.excepciones import ErrorValidacion, ProductoNoEncontrado
from nucleo.utils.validadores import (
    leer_casilla,
    texto_limpio,
    validar_codigo_producto,
    validar_entero,
    validar_longitud,
    validar_opcion,
    validar_precio,
)

GENEROS = ("Hombre", "Mujer", "Unisex")
TALLA_UNICA = "U"
STOCK_INICIAL_MAXIMO = 1000  # el mismo tope que una reposicion



# ---------------- La clase ----------------
class ProductoService:

    def __init__(self, repositorio=None, fotos=None):
        self._repo = repositorio or ProductoRepository()
        self._fotos = fotos or FotoService()


# ---------------- Catalogo, busqueda y destacados ----------------
# Los tres devuelven la misma forma de datos para que el JavaScript no cambie
    def catalogo(self, slug=None):
        return [self._formatear(f) for f in self._repo.catalogo_publico(slug)]

    def buscar(self, texto):
        if not texto or len(texto.strip()) < 2:
            return []
        return [self._formatear(f) for f in self._repo.catalogo_buscar(texto.strip())]

    def destacados(self, limite=8):
        return [self._formatear(f) for f in self._repo.catalogo_destacados(limite)]


# ---------------- Preparar un producto para la API ----------------
# El precio sale del modelo, no de SQL, para que coincida con lo que se cobra
    def _formatear(self, fila):
        tallas = fila.get("tallas") or ""
        producto = self._repo.a_objeto(fila)
        return {
            "id_producto": fila["id_producto"],
            "id_producto_talla": fila["id_producto_talla"],
            "codigo": fila["codigo"],
            "nombre": fila["nombre"],
            "descripcion": fila["descripcion"],
            "categoria": fila["categoria"],
            "categoria_slug": fila["categoria_slug"],
            "precio": float(fila["precio"]),
            "precio_final": float(producto.calcular_precio_final()),
            "descuento": int(fila["descuento_porcentaje"] or 0),
            "en_oferta": fila["precio_oferta"] is not None,
            "imagen": fila["imagen_principal"],
            "alt": fila["alt_text"],
            "material": fila["material"],
            "genero": fila["genero"],
            "stock": int(fila["stock"] or 0),
            "disponible": bool(fila["disponible"]),
            "tallas": tallas.split(",") if tallas else [],
            "tallas_disponibles": int(fila["tallas_disponibles"] or 0),
            "destacado": fila["destacado"],
        }


# ---------------- Detalle de un producto con sus tallas ----------------
    def detalle(self, codigo):
        producto = self._repo.obtener_por_codigo(codigo)
        if producto is None:
            raise ProductoNoEncontrado(codigo)

        datos = producto.a_diccionario()
        datos["tallas"] = self._repo.obtener_tallas_por_producto(producto.id_producto)
        datos["stock"] = sum(t["stock"] for t in datos["tallas"])
        datos["disponible"] = datos["stock"] > 0
        datos["tallas_disponibles"] = sum(1 for t in datos["tallas"] if t["disponible"])
        return datos


# ---------------- Categorias con su rango de precios ----------------
    def categorias(self):
        salida = []
        for categoria in self._repo.obtener_categorias():
            datos = categoria.a_diccionario()
            datos["precio_minimo"] = float(categoria.precio_minimo() or 0)
            datos["precio_maximo"] = float(categoria.precio_maximo() or 0)
            salida.append(datos)
        return salida


# ---------------- Comprobar stock ----------------
    def verificar_disponibilidad(self, id_producto_talla, cantidad):
        return bool(self._repo.hay_stock(id_producto_talla, cantidad))

    def inventario(self, id_producto_talla):
        return self._repo.obtener_inventario(id_producto_talla).a_diccionario()


# ---------------- Inventario para el panel ----------------
    def inventario_completo(self):
        return self._repo.inventario_completo()


# ---------------- Reponer stock ----------------
# Valida la cantidad y despues llama al procedimiento de PostgreSQL
    def reponer_stock(self, codigo_producto, codigo_talla, cantidad, id_administrador):
        if not codigo_producto:
            raise ErrorValidacion("codigo_producto", "Indique el codigo del producto")
        if not codigo_talla:
            raise ErrorValidacion("codigo_talla", "Indique la talla a reponer")

        try:
            unidades = int(cantidad)
        except (TypeError, ValueError):
            raise ErrorValidacion("cantidad", "La cantidad debe ser un numero entero")

        if unidades <= 0:
            raise ErrorValidacion("cantidad", "La cantidad debe ser mayor que cero")
        if unidades > 1000:
            raise ErrorValidacion("cantidad", "No se pueden reponer mas de 1000 unidades a la vez")

        self._repo.reponer_stock(codigo_producto, codigo_talla, unidades, id_administrador)
        return self._repo.obtener_stock(codigo_producto, codigo_talla)



# ============================================================
# GESTION DE PRODUCTOS DESDE EL PANEL
# ============================================================

# ---------------- Lo que necesita la pestana Productos ----------------
    def listar_panel(self):
        return {
            "productos": [self._formatear_panel(f) for f in self._repo.listar_para_panel()],
            "categorias": [{"slug": c["slug"], "nombre": c["nombre"]}
                           for c in self._repo.categorias_activas()],
            "tallas": [t["codigo"] for t in self._repo.todas_las_tallas()],
        }

    @staticmethod
    def _formatear_panel(fila):
        oferta = fila["precio_oferta"]
        return {
            "codigo": fila["codigo"],
            "nombre": fila["nombre"],
            "descripcion": fila["descripcion"],
            "categoria": fila["categoria"],
            "categoria_slug": fila["categoria_slug"],
            "precio": float(fila["precio"]),
            "precio_oferta": float(oferta) if oferta is not None else None,
            "imagen": fila["imagen_principal"],
            "material": fila["material"] or "",
            "genero": fila["genero"],
            "activo": fila["activo"],
            "destacado": fila["destacado"],
            "stock": fila["stock"],
            "tallas": fila["tallas"].split(",") if fila["tallas"] else [],
        }


# ---------------- Crear un producto ----------------
# Primero se valida todo y recien despues se guarda la foto.
# Si la base rechaza el producto, la foto se borra: no queda basura.
    def crear(self, formulario, foto, id_administrador):
        categorias = {c["slug"]: c for c in self._repo.categorias_activas()}
        slug = validar_opcion(formulario.get("categoria"), "categoria", list(categorias))
        datos = self._validar_datos(formulario)
        stock = self._validar_tallas(formulario, slug)

        datos["id_categoria"] = categorias[slug]["id_categoria"]
        datos["codigo"] = self._repo.siguiente_codigo(slug[:3].upper())  # hoodies -> HOO
        datos["imagen_principal"] = self._fotos.guardar(foto)

        try:
            self._repo.crear(datos, stock, id_administrador)
        except Exception:
            self._fotos.borrar(datos["imagen_principal"])
            raise
        return datos["codigo"]


# ---------------- Editar un producto ----------------
# La foto es opcional: si no llega una nueva, se queda la que tenia.
# Si llega, la vieja se borra recien cuando la base ya guardo la nueva.
    def editar(self, codigo, formulario, foto=None):
        codigo = validar_codigo_producto(codigo)
        datos = self._validar_datos(formulario)

        anterior = self._repo.foto_actual(codigo)
        if anterior is None:
            raise ProductoNoEncontrado(codigo)

        nueva = self._fotos.guardar(foto) if foto else None
        try:
            self._repo.actualizar(codigo, datos, nueva)
        except Exception:
            self._fotos.borrar(nueva)
            raise

        if nueva:
            self._fotos.borrar(anterior)
        return codigo


# ---------------- Activar o desactivar ----------------
# Un producto inactivo desaparece de la tienda, pero sigue en los pedidos viejos
    def cambiar_activo(self, codigo, activo):
        codigo = validar_codigo_producto(codigo)
        if not isinstance(activo, bool):
            raise ErrorValidacion("activo", "Debe ser true o false")
        if not self._repo.cambiar_activo(codigo, activo):
            raise ProductoNoEncontrado(codigo)
        return activo


# ---------------- Validar los datos del formulario ----------------
# Son las mismas reglas que los CHECK de la tabla producto, pero con
# un mensaje claro para cada campo
    @staticmethod
    def _validar_datos(formulario):
        nombre = validar_longitud("nombre", formulario.get("nombre"), 3, 120)
        precio = validar_precio(formulario.get("precio"))
        oferta = validar_precio(formulario.get("precio_oferta"), "precio_oferta",
                                obligatorio=False)
        if oferta is not None and oferta >= precio:
            raise ErrorValidacion("precio_oferta", "La oferta debe ser menor que el precio normal")

        material = texto_limpio(formulario.get("material"))
        if len(material) > 80:
            raise ErrorValidacion("material", "No puede superar los 80 caracteres")

        return {
            "nombre": nombre,
            "descripcion": validar_longitud("descripcion", formulario.get("descripcion"), 10, 2000),
            "precio": precio,
            "precio_oferta": oferta,
            "material": material or None,
            "genero": validar_opcion(formulario.get("genero"), "genero", GENEROS),
            "destacado": leer_casilla(formulario.get("destacado")),
            "alt_text": nombre if len(nombre) >= 5 else f"Foto de {nombre}",
        }


# ---------------- Validar las tallas y su stock inicial ----------------
# Cada talla llega como stock_S, stock_M...; vacia = esa talla no se vende.
# Los accesorios solo usan talla unica (U) y la ropa nunca la usa.
    def _validar_tallas(self, formulario, slug):
        es_accesorio = slug == "accesorios"
        stock = {}

        for talla in self._repo.todas_las_tallas():
            campo = f"stock_{talla['codigo']}"
            valor = texto_limpio(formulario.get(campo))
            if not valor:
                continue
            if es_accesorio != (talla["codigo"] == TALLA_UNICA):
                raise ErrorValidacion(campo, "Los accesorios solo usan talla unica (U)"
                                      if es_accesorio else "La ropa no usa talla unica (U)")
            stock[talla["codigo"]] = validar_entero(valor, campo, minimo=0,
                                                    maximo=STOCK_INICIAL_MAXIMO)

        if not stock:
            raise ErrorValidacion("tallas", "Indica el stock de al menos una talla")
        return stock
