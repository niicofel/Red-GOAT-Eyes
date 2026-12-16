# ============================================================
# PRODUCTO REPOSITORY
# Consultas del catalogo, el inventario y las tallas.
# Aqui esta la fabrica que convierte una fila de SQL en el
# objeto correcto: Hoodie, Pantalon o Accesorio.
# ============================================================
from django.db import transaction

from nucleo.database import consultar_todos_admin, consultar_uno_admin, ejecutar_admin
from nucleo.models.accesorio import Accesorio
from nucleo.models.categoria import Categoria
from nucleo.models.hoodie import Hoodie
from nucleo.models.pantalon import Pantalon
from nucleo.models.talla import ProductoTalla, Talla
from nucleo.repositories.base_repository import BaseRepository
from nucleo.utils.excepciones import ProductoNoEncontrado

# ---------------- Consulta base de productos ----------------
# Se reutiliza anadiendole el WHERE que haga falta
SELECT_PRODUCTO = """
    SELECT p.id_producto, p.codigo, p.nombre, p.descripcion, p.precio,
           p.precio_oferta, p.imagen_principal, p.material, p.genero,
           p.activo, p.destacado, c.nombre AS categoria, c.slug AS categoria_slug
    FROM   producto p
    JOIN   categoria c ON c.id_categoria = p.id_categoria
"""



# ---------------- La clase ----------------
class ProductoRepository(BaseRepository):

    @property
    def tabla(self):
        return "producto"

    @property
    def clave_primaria(self):
        return "id_producto"


# ---------------- Fabrica de productos ----------------
# Segun la categoria crea un Hoodie, un Pantalon o un Accesorio. Es polimorfismo
    def a_objeto(self, fila):
        if fila is None:
            return None

        comunes = {
            "id_producto": fila["id_producto"],
            "codigo": fila["codigo"],
            "nombre": fila["nombre"],
            "descripcion": fila["descripcion"],
            "precio": fila["precio"],
            "imagen_principal": fila["imagen_principal"],
            "material": fila.get("material"),
            "genero": fila.get("genero") or "Unisex",
            "precio_oferta": fila.get("precio_oferta"),
            "activo": fila.get("activo", True),
            "destacado": fila.get("destacado", False),
        }

        categoria = fila.get("categoria")

        if categoria == "Hoodies":
            return Hoodie(**comunes, gramaje=self._gramaje(fila.get("material")))
        if categoria == "Pantalones":
            return Pantalon(**comunes, tipo_corte=self._corte(fila["nombre"]))
        if categoria == "Accesorios":
            return Accesorio(**comunes, tipo_accesorio=self._tipo_accesorio(fila["nombre"]))

        raise ProductoNoEncontrado(f"categoria desconocida: {categoria}")

    @staticmethod

# ---------------- Sacar datos del texto del material ----------------
    def _gramaje(material):
        if not material:
            return 380
        for token in material.replace(",", " ").split():
            if token.isdigit() and 200 <= int(token) <= 900:
                return int(token)
        return 380

    @staticmethod
    def _corte(nombre):
        for corte in ("Carpenter", "Workwear", "Baggy", "Loose", "Straight"):
            if corte.lower() in nombre.lower():
                return corte
        return "Baggy"

    @staticmethod
    def _tipo_accesorio(nombre):
        for tipo in ("Gorra", "Gorro", "Collar", "Cadena"):
            if tipo.lower() in nombre.lower():
                return tipo
        return "Gorra"


# ---------------- Buscar productos ----------------
    def obtener_por_id(self, id_producto):
        fila = self._consultar_uno(SELECT_PRODUCTO + " WHERE p.id_producto = %s",
                                   (id_producto,))
        return self.a_objeto(fila)

    def obtener_por_codigo(self, codigo):
        fila = self._consultar_uno(SELECT_PRODUCTO + " WHERE p.codigo = %s", (codigo,))
        return self.a_objeto(fila)

    def obtener_activos(self):
        filas = self._consultar_todos(
            SELECT_PRODUCTO + " WHERE p.activo = TRUE ORDER BY p.codigo")
        return [self.a_objeto(f) for f in filas]

    def obtener_por_categoria(self, slug):
        filas = self._consultar_todos(
            SELECT_PRODUCTO + " WHERE c.slug = %s AND p.activo = TRUE ORDER BY p.codigo",
            (slug,))
        return [self.a_objeto(f) for f in filas]

    def obtener_destacados(self, limite=8):
        filas = self._consultar_todos(
            SELECT_PRODUCTO + " WHERE p.destacado = TRUE AND p.activo = TRUE "
            "ORDER BY p.codigo LIMIT %s", (limite,))
        return [self.a_objeto(f) for f in filas]

    def buscar(self, texto):
        patron = f"%{texto}%"
        filas = self._consultar_todos(
            SELECT_PRODUCTO + " WHERE p.activo = TRUE AND "
            "(p.nombre ILIKE %s OR p.descripcion ILIKE %s OR p.codigo ILIKE %s) "
            "ORDER BY p.codigo", (patron, patron, patron))
        return [self.a_objeto(f) for f in filas]


# ---------------- Catalogo para la tienda ----------------
# Usa la vista v_catalogo_publico, que agrupa el stock de todas las tallas
    def catalogo_publico(self, slug=None):
        sql = "SELECT * FROM v_catalogo_publico WHERE disponible = TRUE"
        parametros = ()
        if slug:
            sql += " AND categoria_slug = %s"
            parametros = (slug,)
        sql += " ORDER BY categoria, codigo"
        return self._consultar_todos(sql, parametros)


# ---------------- Inventario de una talla concreta ----------------
    def obtener_inventario(self, id_producto_talla):
        fila = self._consultar_uno("""
            SELECT pt.id_producto_talla, pt.stock, pt.stock_minimo,
                   t.id_talla, t.codigo AS talla_codigo, t.descripcion AS talla_descripcion,
                   t.orden AS talla_orden,
                   p.id_producto, p.codigo, p.nombre, p.descripcion, p.precio,
                   p.precio_oferta, p.imagen_principal, p.material, p.genero,
                   p.activo, p.destacado, c.nombre AS categoria
            FROM   producto_talla pt
            JOIN   producto p ON p.id_producto = pt.id_producto
            JOIN   categoria c ON c.id_categoria = p.id_categoria
            JOIN   talla t ON t.id_talla = pt.id_talla
            WHERE  pt.id_producto_talla = %s
        """, (id_producto_talla,))

        if fila is None:
            raise ProductoNoEncontrado(id_producto_talla)

        producto = self.a_objeto(fila)
        talla = Talla(fila["id_talla"], fila["talla_codigo"],
                      fila["talla_descripcion"], fila["talla_orden"])
        return ProductoTalla(fila["id_producto_talla"], producto, talla,
                             fila["stock"], fila["stock_minimo"])


# ---------------- Preguntar si hay stock ----------------
# Llama a la funcion fn_verificar_stock de PostgreSQL
    def hay_stock(self, id_producto_talla, cantidad):
        return self._consultar_valor("SELECT fn_verificar_stock(%s, %s) AS hay",
                                     (id_producto_talla, cantidad))


# ---------------- Categorias con sus productos ----------------
    def obtener_categorias(self):
        filas = self._consultar_todos("""
            SELECT c.id_categoria, c.nombre, c.slug, c.descripcion,
                   c.imagen_portada, c.activa
            FROM   categoria c
            WHERE  c.activa = TRUE
            ORDER  BY c.id_categoria
        """)
        categorias = []
        for fila in filas:
            categoria = Categoria(fila["id_categoria"], fila["nombre"], fila["slug"],
                                  fila["descripcion"], fila["imagen_portada"],
                                  fila["activa"])
            for producto in self.obtener_por_categoria(fila["slug"]):
                categoria.agregar_producto(producto)
            categorias.append(categoria)
        return categorias


# ---------------- Tallas de un producto con su stock ----------------
# Esto es lo que necesita la ficha para mostrar S, M, L y XL
    def obtener_tallas_por_producto(self, id_producto):
        filas = self._consultar_todos("""
            SELECT pt.id_producto_talla, pt.stock, pt.stock_minimo,
                   t.codigo AS nombre_talla, t.descripcion AS talla_descripcion
            FROM   producto_talla pt
            JOIN   talla t ON t.id_talla = pt.id_talla
            WHERE  pt.id_producto = %s
            ORDER  BY t.orden
        """, (id_producto,))
        return [
            {
                "id_producto_talla": f["id_producto_talla"],
                "nombre_talla": f["nombre_talla"],
                "descripcion": f["talla_descripcion"],
                "stock": f["stock"],
                "disponible": f["stock"] > 0,
            }
            for f in filas
        ]


# ---------------- Busqueda por texto ----------------
    def catalogo_buscar(self, texto):
        patron = f"%{texto}%"
        return self._consultar_todos("""
            SELECT * FROM v_catalogo_publico
            WHERE  nombre ILIKE %s OR descripcion ILIKE %s OR codigo ILIKE %s
            ORDER  BY categoria, codigo
        """, (patron, patron, patron))

    def catalogo_destacados(self, limite=8):
        return self._consultar_todos("""
            SELECT * FROM v_catalogo_publico
            WHERE  destacado = TRUE AND disponible = TRUE
            ORDER  BY codigo
            LIMIT  %s
        """, (limite,))


# ---------------- Inventario completo para el panel ----------------
# Las 72 combinaciones, marcando cuales estan criticas o agotadas
    def inventario_completo(self):
        filas = self._consultar_todos("""
            SELECT p.codigo, p.nombre, c.nombre AS categoria,
                   t.codigo AS talla, t.orden AS talla_orden,
                   pt.id_producto_talla, pt.stock, pt.stock_minimo
            FROM   producto_talla pt
            JOIN   producto  p ON p.id_producto  = pt.id_producto
            JOIN   categoria c ON c.id_categoria = p.id_categoria
            JOIN   talla     t ON t.id_talla     = pt.id_talla
            WHERE  p.activo = TRUE
            ORDER  BY p.codigo, t.orden
        """)
        return [
            {
                "codigo": f["codigo"],
                "nombre": f["nombre"],
                "categoria": f["categoria"],
                "talla": f["talla"],
                "id_producto_talla": f["id_producto_talla"],
                "stock": f["stock"],
                "stock_minimo": f["stock_minimo"],
                "critico": f["stock"] <= f["stock_minimo"],
                "agotado": f["stock"] == 0,
            }
            for f in filas
        ]

    def obtener_stock(self, codigo_producto, codigo_talla):
        fila = self._consultar_uno("""
            SELECT p.codigo, p.nombre, t.codigo AS talla,
                   pt.id_producto_talla, pt.stock, pt.stock_minimo
            FROM   producto_talla pt
            JOIN   producto p ON p.id_producto = pt.id_producto
            JOIN   talla    t ON t.id_talla    = pt.id_talla
            WHERE  p.codigo = %s AND t.codigo = %s
        """, (codigo_producto, codigo_talla))
        return dict(fila) if fila else None


# ---------------- Reponer stock ----------------
# Llama al procedimiento sp_reponer_stock, que valida y audita
    def reponer_stock(self, codigo_producto, codigo_talla, cantidad, id_administrador):
        from nucleo.database import llamar_procedimiento
        llamar_procedimiento("sp_reponer_stock",
                             (codigo_producto, codigo_talla, cantidad, id_administrador))
        return True




# ============================================================
# GESTION DE PRODUCTOS DESDE EL PANEL
# Todo esto usa la conexion del panel (rge_panel): la tienda
# (rge_flask) no tiene permiso para crear ni modificar productos.
# Lo que escribe va dentro de transaction.atomic(using="panel"):
# o se guarda todo, o no se guarda nada.
# ============================================================

# ---------------- Todos los productos, tambien inactivos y agotados ----------------
    def listar_para_panel(self):
        return consultar_todos_admin("""
            SELECT p.codigo, p.nombre, p.descripcion, p.precio, p.precio_oferta,
                   p.imagen_principal, p.material, p.genero, p.activo, p.destacado,
                   c.nombre AS categoria, c.slug AS categoria_slug,
                   COALESCE(SUM(pt.stock), 0)::INT AS stock,
                   STRING_AGG(t.codigo, ',' ORDER BY t.orden) AS tallas
            FROM      producto p
            JOIN      categoria c ON c.id_categoria = p.id_categoria
            LEFT JOIN producto_talla pt ON pt.id_producto = p.id_producto
            LEFT JOIN talla t ON t.id_talla = pt.id_talla
            GROUP BY  p.id_producto, c.nombre, c.slug
            ORDER BY  p.codigo
        """)

    def categorias_activas(self):
        return consultar_todos_admin("""
            SELECT id_categoria, nombre, slug FROM categoria
            WHERE  activa = TRUE ORDER BY id_categoria
        """)

    def todas_las_tallas(self):
        return consultar_todos_admin("SELECT codigo, descripcion FROM talla ORDER BY orden")

    def foto_actual(self, codigo):
        fila = consultar_uno_admin("SELECT imagen_principal FROM producto WHERE codigo = %s",
                                   (codigo,))
        return fila["imagen_principal"] if fila else None


# ---------------- Siguiente codigo libre ----------------
# Si el ultimo hoodie es RGE-HOO-008, el siguiente es RGE-HOO-009
    def siguiente_codigo(self, prefijo):
        fila = consultar_uno_admin("""
            SELECT COALESCE(MAX(RIGHT(codigo, 3)::INT), 0) + 1 AS numero
            FROM   producto
            WHERE  codigo LIKE %s
        """, (f"RGE-{prefijo}-%",))
        return f"RGE-{prefijo}-{fila['numero']:03d}"


# ---------------- Crear un producto con sus tallas y su foto ----------------
# Las tallas nacen con stock 0 y el stock inicial entra con
# sp_reponer_stock: asi queda registrado en la auditoria
    def crear(self, datos, stock_por_talla, id_administrador):
        with transaction.atomic(using="panel"):
            fila = consultar_uno_admin("""
                INSERT INTO producto (id_categoria, codigo, nombre, descripcion, precio,
                                      precio_oferta, imagen_principal, material, genero,
                                      destacado)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id_producto
            """, (datos["id_categoria"], datos["codigo"], datos["nombre"], datos["descripcion"],
                  datos["precio"], datos["precio_oferta"], datos["imagen_principal"],
                  datos["material"], datos["genero"], datos["destacado"]))
            id_producto = fila["id_producto"]

            for codigo_talla, cantidad in stock_por_talla.items():
                ejecutar_admin("""
                    INSERT INTO producto_talla (id_producto, id_talla, stock)
                    SELECT %s, id_talla, 0 FROM talla WHERE codigo = %s
                """, (id_producto, codigo_talla))
                if cantidad > 0:
                    ejecutar_admin("CALL sp_reponer_stock(%s, %s, %s, %s)",
                                   (datos["codigo"], codigo_talla, cantidad, id_administrador))

            ejecutar_admin("""
                INSERT INTO imagen_producto (id_producto, url, alt_text, orden)
                VALUES (%s, %s, %s, 1)
            """, (id_producto, datos["imagen_principal"], datos["alt_text"]))
        return id_producto


# ---------------- Editar los datos (y la foto, si llega una nueva) ----------------
# El trigger trg_auditar_producto guarda en la auditoria el antes y el despues
    def actualizar(self, codigo, datos, nueva_foto=None):
        with transaction.atomic(using="panel"):
            fila = consultar_uno_admin("""
                UPDATE producto
                SET    nombre = %s, descripcion = %s, precio = %s, precio_oferta = %s,
                       material = %s, genero = %s, destacado = %s,
                       imagen_principal = COALESCE(%s, imagen_principal)
                WHERE  codigo = %s
                RETURNING id_producto
            """, (datos["nombre"], datos["descripcion"], datos["precio"], datos["precio_oferta"],
                  datos["material"], datos["genero"], datos["destacado"], nueva_foto, codigo))
            if fila is None:
                return False

            ejecutar_admin("""
                UPDATE imagen_producto
                SET    alt_text = %s, url = COALESCE(%s, url)
                WHERE  id_producto = %s AND orden = 1
            """, (datos["alt_text"], nueva_foto, fila["id_producto"]))
        return True


# ---------------- Activar o desactivar ----------------
# Un producto nunca se borra: los pedidos viejos lo necesitan
    def cambiar_activo(self, codigo, activo):
        with transaction.atomic(using="panel"):
            return ejecutar_admin("UPDATE producto SET activo = %s WHERE codigo = %s",
                                  (activo, codigo)) > 0
