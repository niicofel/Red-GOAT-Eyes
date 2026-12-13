BEGIN;
DO $$
DECLARE
    v_cliente INT;  v_dir INT;  v_pt INT;  v_codigo VARCHAR(20);
    v_antes INT;    v_despues INT;
BEGIN
    CALL sp_registrar_cliente('prueba@example.com', repeat('x', 60), 'Cliente', 'Prueba',
                              NULL, NULL, 1, NULL, v_cliente);
    INSERT INTO direccion_envio (id_cliente, id_ciudad, calle_principal)
    VALUES (v_cliente, 1, 'Av. de prueba 123') RETURNING id_direccion INTO v_dir;

    SELECT MIN(id_producto_talla) INTO v_pt FROM producto_talla;
    SELECT stock INTO v_antes FROM producto_talla WHERE id_producto_talla = v_pt;

    CALL sp_registrar_pedido(v_cliente, v_dir, 1,
         jsonb_build_array(jsonb_build_object('id_producto_talla', v_pt, 'cantidad', 2)),
         NULL, v_codigo);
    CALL sp_cambiar_estado_pedido(v_codigo, 'Pagado');

    SELECT stock INTO v_despues FROM producto_talla WHERE id_producto_talla = v_pt;
    RAISE NOTICE 'Pedido %: stock % -> %, recibos en cola: %',
        v_codigo, v_antes, v_despues, (SELECT COUNT(*) FROM envio_correo);
END $$;
ROLLBACK;
SELECT setval('seq_codigo_pedido', 1, false);  -- la secuencia no se deshace con ROLLBACK
