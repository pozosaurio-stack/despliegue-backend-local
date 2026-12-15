-- La imagen de PostgreSQL ejecuta este archivo con psql al crear el volumen.
\set ON_ERROR_STOP on
\getenv api_user API_DB_USER
\getenv api_password API_DB_PASSWORD

BEGIN;
CREATE ROLE :"api_user" LOGIN PASSWORD :'api_password';

CREATE TABLE public.productos (
    id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre  varchar(100) NOT NULL CHECK (length(btrim(nombre)) > 0),
    precio  numeric(10,2) NOT NULL CHECK (precio BETWEEN 0 AND 99999999.99),
    stock   integer NOT NULL CHECK (stock BETWEEN 0 AND 1000000)
);

INSERT INTO public.productos (nombre, precio, stock) VALUES
    ('Teclado mecánico',       58.90, 12),
    ('Mouse inalámbrico',     18.50, 26),
    ('Monitor de 24 pulgadas', 168.00, 4),
    ('Hub USB-C',              24.75, 0);

-- El backend solo necesita consultar y modificar productos.
GRANT CONNECT ON DATABASE :"DBNAME" TO :"api_user";
GRANT USAGE ON SCHEMA public TO :"api_user";
GRANT SELECT, INSERT, UPDATE, DELETE ON public.productos TO :"api_user";
GRANT USAGE ON SEQUENCE public.productos_id_seq TO :"api_user";
COMMIT;
