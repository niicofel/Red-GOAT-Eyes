-- ============================================================
-- 02 · DATOS INICIALES
-- Carga provincias, ciudades, categorias, tallas y los 24
-- productos. Tambien crea usuarios y pedidos de ejemplo.
-- ============================================================
INSERT INTO provincia (nombre) VALUES
    ('Azuay'),
    ('Bolivar'),
    ('Canar'),
    ('Carchi'),
    ('Chimborazo'),
    ('Cotopaxi'),
    ('El Oro'),
    ('Esmeraldas'),
    ('Galapagos'),
    ('Guayas'),
    ('Imbabura'),
    ('Loja'),
    ('Los Rios'),
    ('Manabi'),
    ('Morona Santiago'),
    ('Napo'),
    ('Orellana'),
    ('Pastaza'),
    ('Pichincha'),
    ('Santa Elena'),
    ('Santo Domingo de los Tsachilas'),
    ('Sucumbios'),
    ('Tungurahua'),
    ('Zamora Chinchipe')
ON CONFLICT (nombre) DO NOTHING;



INSERT INTO ciudad (id_provincia, nombre, costo_envio_base)
SELECT p.id_provincia, datos.ciudad, 0.00
FROM (VALUES
    ('Pichincha',                      'Quito'),
    ('Pichincha',                      'Sangolqui'),
    ('Guayas',                         'Guayaquil'),
    ('Guayas',                         'Duran'),
    ('Guayas',                         'Samborondon'),
    ('Azuay',                          'Cuenca'),
    ('Tungurahua',                     'Ambato'),
    ('Manabi',                         'Portoviejo'),
    ('Manabi',                         'Manta'),
    ('Manabi',                         'Chone'),
    ('Loja',                           'Loja'),
    ('Imbabura',                       'Ibarra'),
    ('Chimborazo',                     'Riobamba'),
    ('El Oro',                         'Machala'),
    ('El Oro',                         'Pasaje'),
    ('Esmeraldas',                     'Esmeraldas'),
    ('Santo Domingo de los Tsachilas', 'Santo Domingo'),
    ('Santa Elena',                    'Santa Elena'),
    ('Los Rios',                       'Babahoyo'),
    ('Cotopaxi',                       'Latacunga'),
    ('Bolivar',                        'Guaranda'),
    ('Canar',                          'Azogues'),
    ('Carchi',                         'Tulcan'),
    ('Morona Santiago',                'Macas'),
    ('Napo',                           'Tena'),
    ('Orellana',                       'Puerto Francisco de Orellana'),
    ('Pastaza',                        'Puyo'),
    ('Sucumbios',                      'Nueva Loja'),
    ('Zamora Chinchipe',               'Zamora'),
    ('Galapagos',                      'Puerto Baquerizo Moreno')
) AS datos(provincia, ciudad)
JOIN provincia p ON p.nombre = datos.provincia
ON CONFLICT (id_provincia, nombre) DO NOTHING;



INSERT INTO categoria (nombre, slug, descripcion, imagen_portada, activa) VALUES
    ('Hoodies',    'hoodies',
     'Hoodies oversize de gramaje pesado y siluetas boxy.',
     'assets/img/categorias/Hoodie1Portada.png', TRUE),

    ('Pantalones', 'pantalones',
     'Pantalones baggy, loose fit y workwear en denim y algodon.',
     'assets/img/categorias/Pantalon1Portada.png', TRUE),

    ('Accesorios', 'accesorios',
     'Gorras, gorros, collares y cadenas para completar el outfit.',
     'assets/img/categorias/Accesorios1Portada.png', TRUE)
ON CONFLICT (nombre) DO NOTHING;



INSERT INTO talla (codigo, descripcion, orden) VALUES
    ('XS',  'Extra Small',  1),
    ('S',   'Small',        2),
    ('M',   'Medium',       3),
    ('L',   'Large',        4),
    ('XL',  'Extra Large',  5),
    ('XXL', 'Double XL',    6),
    ('U',   'Talla unica',  7)
ON CONFLICT (codigo) DO NOTHING;



INSERT INTO estado_pedido (nombre, descripcion, orden) VALUES
    ('Pendiente',      'El pedido fue creado pero aun no se confirma el pago', 1),
    ('Pagado',         'El pago fue confirmado y se genera el recibo',         2),
    ('En preparacion', 'El pedido se esta empacando en bodega',                3),
    ('Enviado',        'El pedido salio hacia la direccion de entrega',        4),
    ('Entregado',      'El cliente recibio el pedido conforme',                5),
    ('Cancelado',      'El pedido fue anulado y el stock devuelto',            6)
ON CONFLICT (nombre) DO NOTHING;


INSERT INTO metodo_pago (nombre, activo) VALUES
    ('Transferencia bancaria',  TRUE),
    ('Efectivo contra entrega', TRUE),
    ('Deuna',                   TRUE),
    ('Tarjeta de credito',      TRUE)
ON CONFLICT (nombre) DO NOTHING;



INSERT INTO asunto_contacto (nombre, activo) VALUES
    ('Consulta',   TRUE),
    ('Reclamo',    TRUE),
    ('Sugerencia', TRUE)
ON CONFLICT (nombre) DO NOTHING;


INSERT INTO producto (id_categoria, codigo, nombre, descripcion, precio,
                      imagen_principal, material, genero, activo, destacado)
SELECT c.id_categoria, datos.codigo, datos.nombre, datos.descripcion,
       datos.precio::NUMERIC(10,2), datos.imagen, datos.material,
       'Unisex', TRUE, datos.destacado
FROM (VALUES
    ('Hoodies', 'RGE-HOO-001', 'SUPERNOVA',
     'Hoodie oversize con estampado frontal de gran formato. Corte boxy y capucha forrada.',
     '35.00', 'assets/img/productos/Hoodie1.png', 'Algodon 80% poliester 20%, 380 gsm', TRUE),

    ('Hoodies', 'RGE-HOO-002', 'FADED ART',
     'Hoodie con lavado desgastado y grafica artistica en la espalda. Hombros caidos.',
     '35.00', 'assets/img/productos/Hoodie2.png', 'Algodon 80% poliester 20%, 380 gsm', FALSE),

    ('Hoodies', 'RGE-HOO-003', 'SCARLET CROS',
     'Hoodie de silueta amplia con bordado en pecho y punos acanalados reforzados.',
     '35.00', 'assets/img/productos/Hoodie3.png', 'Algodon 80% poliester 20%, 380 gsm', FALSE),

    ('Hoodies', 'RGE-HOO-004', 'COLD SPIRIT',
     'Hoodie de gramaje pesado pensado para clima frio. Interior perchado.',
     '35.00', 'assets/img/productos/Hoodie4.png', 'Algodon 80% poliester 20%, 400 gsm', FALSE),

    ('Hoodies', 'RGE-HOO-005', 'EMERALD SAINT',
     'Hoodie con paleta verde profunda y grafica serigrafiada a dos tintas.',
     '35.00', 'assets/img/productos/Hoodie5.png', 'Algodon 80% poliester 20%, 380 gsm', FALSE),

    ('Hoodies', 'RGE-HOO-006', 'NOIR BOTANICA',
     'Hoodie negro con motivo botanico en tono sobre tono. Acabado mate.',
     '35.00', 'assets/img/productos/Hoodie6.png', 'Algodon 80% poliester 20%, 380 gsm', TRUE),

    ('Hoodies', 'RGE-HOO-007', 'HAVEN',
     'Hoodie minimalista de linea limpia, sin estampado frontal. Bolsillo canguro.',
     '35.00', 'assets/img/productos/Hoodie7.png', 'Algodon 80% poliester 20%, 380 gsm', FALSE),

    ('Hoodies', 'RGE-HOO-008', 'COBALT BLOOM',
     'Hoodie con grafica floral en azul cobalto sobre base oscura. Edicion limitada.',
     '35.00', 'assets/img/productos/Hoodie8.png', 'Algodon 80% poliester 20%, 380 gsm', FALSE),

    ('Pantalones', 'RGE-PAN-001', 'GRAVITY Baggy Denim',
     'Pantalon baggy en denim rigido con caida amplia desde la cadera.',
     '29.99', 'assets/img/productos/Pantalones1.png', 'Denim 100% algodon, 14 oz', TRUE),

    ('Pantalones', 'RGE-PAN-002', 'ONYX Core Loose',
     'Pantalon loose fit en negro solido. Bolsillos laterales profundos.',
     '29.99', 'assets/img/productos/Pantalones2.png', 'Algodon 98% elastano 2%', FALSE),

    ('Pantalones', 'RGE-PAN-003', 'UTILITY Carpenter Blue',
     'Pantalon carpintero con presilla para herramientas y doble costura.',
     '29.99', 'assets/img/productos/Pantalones3.png', 'Denim 100% algodon, 12 oz', FALSE),

    ('Pantalones', 'RGE-PAN-004', 'INDIGO MIST Denim',
     'Denim en tono indigo claro con lavado suave y corte recto amplio.',
     '29.99', 'assets/img/productos/Pantalones4.png', 'Denim 100% algodon, 13 oz', FALSE),

    ('Pantalones', 'RGE-PAN-005', 'ASH Straight Baggy',
     'Pantalon recto baggy en gris ceniza. Pretina reforzada con cinco pasadores.',
     '29.99', 'assets/img/productos/Pantalones5.png', 'Algodon 100%, 12 oz', FALSE),

    ('Pantalones', 'RGE-PAN-006', 'STARDUST Acid Wash',
     'Denim con lavado acido irregular. Cada pieza tiene un patron unico.',
     '29.99', 'assets/img/productos/Pantalones6.png', 'Denim 100% algodon, 13 oz', TRUE),

    ('Pantalones', 'RGE-PAN-007', 'IVORY Workwear Pant',
     'Pantalon workwear en marfil con refuerzos en rodilla y bolsillo de regla.',
     '29.99', 'assets/img/productos/Pantalones7.png', 'Lona de algodon 100%, 10 oz', FALSE),

    ('Pantalones', 'RGE-PAN-008', 'SKYLINE Loose Fit',
     'Pantalon loose de caida vertical y tobillo abierto. Silueta arquitectonica.',
     '29.99', 'assets/img/productos/Pantalones8.png', 'Algodon 98% elastano 2%', FALSE),

    ('Accesorios', 'RGE-ACC-001', 'Gorro Alas de Espolon Oseo',
     'Gorro tejido de punto grueso con aplicacion lateral. Diseno de autor.',
     '25.00', 'assets/img/productos/Accesorios1.png', 'Acrilico 100%', FALSE),

    ('Accesorios', 'RGE-ACC-002', 'Collar cubano estilo Miami',
     'Collar de eslabon cubano con cierre de seguridad. Acabado brillante.',
     '15.00', 'assets/img/productos/Accesorios2.png', 'Acero inoxidable 316L', FALSE),

    ('Accesorios', 'RGE-ACC-003', 'Cadena de acero inoxidable banada en plata',
     'Cadena de eslabon fino banada en plata. Resistente al agua y al oxido.',
     '16.00', 'assets/img/productos/Accesorios3.png', 'Acero inoxidable banado en plata', FALSE),

    ('Accesorios', 'RGE-ACC-004', 'Gorra Los Angeles Dodgers MLB Floral',
     'Gorra snapback con bordado del equipo y forro interior floral.',
     '79.00', 'assets/img/productos/Accesorios4.png', 'Poliester 100%', TRUE),

    ('Accesorios', 'RGE-ACC-005', 'Gorra Los Angeles Dodgers MLB Cloud',
     'Gorra con degradado tipo nube y visera plana. Ajuste trasero regulable.',
     '75.00', 'assets/img/productos/Accesorios5.png', 'Poliester 100%', FALSE),

    ('Accesorios', 'RGE-ACC-006', 'Gorra Los Angeles Dodgers MLB Food Icon',
     'Gorra de edicion especial con iconos bordados en la visera.',
     '69.99', 'assets/img/productos/Accesorios6.png', 'Poliester 100%', FALSE),

    ('Accesorios', 'RGE-ACC-007', 'Gorra Chicago Cubs MLB Mascots',
     'Gorra con la mascota del equipo bordada en frente y lateral.',
     '73.00', 'assets/img/productos/Accesorios7.png', 'Poliester 100%', FALSE),

    ('Accesorios', 'RGE-ACC-008', 'Gorra New York Yankees MLB Many Patch',
     'Gorra con multiples parches cosidos. Pieza de coleccion.',
     '75.00', 'assets/img/productos/Accesorios8.png', 'Poliester 100%', TRUE)

) AS datos(categoria, codigo, nombre, descripcion, precio, imagen, material, destacado)
JOIN categoria c ON c.nombre = datos.categoria
ON CONFLICT (codigo) DO NOTHING;


-- Hoodies y pantalones en S, M, L y XL; accesorios en talla unica. 20 unidades cada uno
INSERT INTO producto_talla (id_producto, id_talla, stock, stock_minimo)
SELECT p.id_producto, t.id_talla, 20, 3
FROM   producto  p
JOIN   categoria c ON c.id_categoria = p.id_categoria
JOIN   talla     t ON (c.nombre IN ('Hoodies', 'Pantalones') AND t.codigo IN ('S', 'M', 'L', 'XL'))
                   OR (c.nombre = 'Accesorios'               AND t.codigo = 'U')
ON CONFLICT (id_producto, id_talla) DO NOTHING;


INSERT INTO imagen_producto (id_producto, url, alt_text, orden)
SELECT p.id_producto, p.imagen_principal,
       CASE
           WHEN p.codigo LIKE 'RGE-HOO%' THEN 'Hoodie ' || p.nombre
           WHEN p.codigo LIKE 'RGE-PAN%' THEN 'Pantalon ' || p.nombre
           ELSE p.nombre
       END,
       1
FROM producto p
ON CONFLICT (id_producto, orden) DO NOTHING;
