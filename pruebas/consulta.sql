-- En pgAdmin, abre Query Tool sobre la base inventario.
SELECT id, nombre, precio, stock, precio * stock AS valor_total
FROM public.productos
ORDER BY id;

-- Ejecuta esta segunda consulta para comparar los totales con la interfaz.
SELECT COUNT(*) AS productos, COALESCE(SUM(stock), 0) AS unidades,
       COALESCE(SUM(precio * stock), 0) AS valor
FROM public.productos;
