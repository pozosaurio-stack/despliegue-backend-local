# Informe de práctica — Semana 8

## Despliegue local de un backend con Docker, PostgreSQL y pgAdmin

**Estudiante:** Pedro Pozo<br>
**Fecha:** 14 de diciembre de 2026<br>
**Aplicación:** Inventario de productos<br>
**Tecnologías:** Python 3.12, FastAPI, Psycopg, PostgreSQL 17, pgAdmin 4 y Docker Compose.

## 1. Introducción

Esta práctica organiza una aplicación de inventario en tres servicios: un backend que administra productos, una base PostgreSQL que conserva los registros y un panel pgAdmin para consultar y administrar la base. El archivo `docker-compose.yml` reúne la configuración de estos servicios y permite preparar el entorno local mediante un mismo procedimiento.

La aplicación implementa un CRUD sobre la tabla `public.productos`: permite crear, consultar, actualizar y eliminar productos. También incluye una interfaz web y documentación interactiva de la API. Se entregan un Dockerfile de una etapa y otro de dos etapas para estudiar la optimización de la imagen.

## 2. Objetivos

- Configurar PostgreSQL y pgAdmin con una red compartida y volúmenes persistentes.
- Implementar un backend con las cuatro operaciones CRUD sobre una tabla.
- Construir la imagen del backend y levantar sus contenedores con Docker Compose.
- Separar las variables de configuración mediante un archivo `.env`.
- Investigar y aplicar una construcción multi-stage, y establecer cómo comparar su tamaño con una imagen de una etapa.

## 3. Estructura de la entrega

| Archivo o carpeta | Función |
| --- | --- |
| [docker-compose.yml](../docker-compose.yml) | Define servicios, puertos, red, volúmenes, variables y comprobaciones de salud. |
| [Dockerfile](../Dockerfile) | Construye la imagen mediante las etapas `construccion` y `ejecucion`. |
| [Dockerfile.simple](../Dockerfile.simple) | Construye una referencia de una etapa para comparar tamaños. |
| [.env.example](../.env.example) | Plantilla con valores de demostración para el entorno local. |
| [.gitignore](../.gitignore) y [.dockerignore](../.dockerignore) | Excluyen archivos locales de Git y del contexto de construcción. |
| [app/main.py](../app/main.py) | Implementa los endpoints, validaciones y consultas SQL. |
| [app/static/](../app/static/) | Contiene la interfaz web del inventario. |
| [db/01_inventario.sql](../db/01_inventario.sql) | Crea la tabla, los datos iniciales y el rol del backend. |
| [pgadmin/servers.json](../pgadmin/servers.json) | Registra la conexión de pgAdmin con PostgreSQL. |
| [pruebas/verificar.py](../pruebas/verificar.py) | Ejecuta comprobaciones HTTP, CRUD y consultas directas a PostgreSQL. |
| [pruebas/verificar_pgadmin.py](../pruebas/verificar_pgadmin.py) | Comprueba la conexión con PostgreSQL y ejecuta consultas mediante la sesión HTTP y Query Tool de pgAdmin. |
| [pruebas/persistencia.ps1](../pruebas/persistencia.ps1) | Recrea los contenedores y comprueba que se conserva un producto temporal. |
| [INICIAR.bat](../INICIAR.bat), [DETENER.bat](../DETENER.bat) y [COMPARAR.bat](../COMPARAR.bat) | Automatizan el inicio, cierre y comparación en Windows. |

## 4. Arquitectura, red y persistencia

```mermaid
flowchart LR
    N[Navegador local] -->|127.0.0.1:8000| B[Backend FastAPI]
    N -->|127.0.0.1:5050| A[pgAdmin]
    subgraph R[Red bridge inventario]
        B -->|postgres:5432| P[PostgreSQL]
        A -->|postgres:5432| P
    end
    P --- V[(datos_postgres)]
    A --- W[(datos_pgadmin)]
```

Los tres servicios pertenecen a la red `inventario`, de tipo `bridge`. El backend y pgAdmin utilizan el nombre de servicio `postgres` y el puerto interno `5432`. Compose permite que los contenedores se encuentren por sus nombres de servicio, evitando depender de una IP que puede cambiar al recrearlos. [Documentación de redes de Compose](https://docs.docker.com/compose/how-tos/networking/).

| Servicio | Imagen | Puerto dentro del contenedor | Acceso desde el equipo |
| --- | --- | --- | --- |
| `postgres` | `postgres:17-bookworm` | 5432 | No se publica un puerto al host. |
| `pgadmin` | `dpage/pgadmin4:9.14` | 8080 | `127.0.0.1:5050` por defecto. |
| `backend` | `inventario-backend:local` | 8000 | `127.0.0.1:8000` por defecto. |

El volumen `datos_postgres` se monta en `/var/lib/postgresql/data` y `datos_pgadmin` en `/var/lib/pgadmin`. El primero conserva los registros; el segundo conserva la configuración del panel. Los volúmenes tienen un ciclo de vida independiente del contenedor, por lo que pueden reutilizarse después de recrearlo. [Documentación de volúmenes](https://docs.docker.com/engine/storage/volumes/).

Para PostgreSQL 17, la ruta de datos utilizada corresponde a la indicada por la imagen oficial. El script SQL se monta como archivo de solo lectura en `/docker-entrypoint-initdb.d/01_inventario.sql`. La imagen lo ejecuta durante la inicialización de un directorio de datos vacío; no vuelve a aplicarlo automáticamente a una base existente. [Imagen oficial de PostgreSQL](https://hub.docker.com/_/postgres).

Los servicios dependientes incluyen `depends_on` con `condition: service_healthy`. Así esperan a que PostgreSQL pueda responder a una consulta sobre la tabla usando el rol del backend. Esto comprueba más que la mera existencia de un proceso. Compose utiliza la condición de salud para decidir cuándo iniciar las dependencias. [Orden de inicio en Compose](https://docs.docker.com/compose/how-tos/startup-order/).

## 5. Configuración mediante `.env`

Para una copia obtenida de Git, se prepara el archivo local a partir de la plantilla. En PowerShell, desde la raíz del proyecto:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

En Linux o macOS:

```bash
test -f .env || cp .env.example .env
```

| Variable | Uso |
| --- | --- |
| `POSTGRES_DB` | Nombre de la base; el ejemplo utiliza `inventario`. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciales del administrador de PostgreSQL. |
| `API_DB_USER` / `API_DB_PASSWORD` | Credenciales del rol con el que trabaja el backend. |
| `PGADMIN_DEFAULT_EMAIL` / `PGADMIN_DEFAULT_PASSWORD` | Acceso inicial al panel pgAdmin. |
| `API_PORT` | Puerto local del backend; predeterminado: 8000. |
| `PGADMIN_PORT` | Puerto local del panel; predeterminado: 5050. |

Compose sustituye las expresiones `${VARIABLE}` con los valores de configuración. En los campos obligatorios se usa `${VARIABLE:?mensaje}`, de modo que la validación falla si falta un valor. Las variables que recibe Psycopg se asignan como `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` y `PGPASSWORD`. El archivo `.env` no pasa por sí solo al contenedor: el apartado `environment` establece qué valores se transmiten. [Interpolación de variables en Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).

`.env` queda excluido de Git. La plantilla contiene credenciales de demostración, destinadas a este laboratorio local. Cambiar una clave en `.env` después de inicializar un volumen no modifica automáticamente la contraseña ya guardada en PostgreSQL o pgAdmin.

## 6. Base de datos y backend CRUD

La tabla definida en el script SQL tiene esta estructura:

```sql
CREATE TABLE public.productos (
    id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre  varchar(100) NOT NULL CHECK (length(btrim(nombre)) > 0),
    precio  numeric(10,2) NOT NULL CHECK (precio BETWEEN 0 AND 99999999.99),
    stock   integer NOT NULL CHECK (stock BETWEEN 0 AND 1000000)
);
```

El identificador se genera automáticamente. El precio se almacena como `NUMERIC(10,2)` y el stock como entero. Además de crear cuatro productos de muestra, el script crea el rol de aplicación y le concede acceso a la base, uso del esquema y de la secuencia, y permisos `SELECT`, `INSERT`, `UPDATE` y `DELETE` sobre la tabla. El backend no necesita utilizar el administrador de PostgreSQL.

FastAPI recibe JSON y valida nombres, precios y existencias antes de ejecutar las operaciones. Psycopg utiliza parámetros `%s` junto con una tupla de valores, por ejemplo:

```python
db.execute(
    "SELECT id, nombre, precio, stock FROM public.productos WHERE id = %s",
    (id,),
)
```

| Operación | Método y ruta | Respuesta correcta |
| --- | --- | --- |
| Crear | `POST /api/productos` | 201, producto creado y cabecera `Location`. |
| Consultar todos | `GET /api/productos` | 200 y lista ordenada por ID. |
| Consultar uno | `GET /api/productos/{id}` | 200 y producto encontrado. |
| Actualizar | `PUT /api/productos/{id}` | 200 y producto actualizado. |
| Eliminar | `DELETE /api/productos/{id}` | 204 sin cuerpo. |
| Comprobar conexión | `GET /salud` | 200 si PostgreSQL responde a la consulta de la tabla. |

Una entrada inválida devuelve 422; un ID válido que no corresponde a un registro devuelve 404. Si falla la conexión con PostgreSQL, el manejador de errores operativos devuelve 503. La documentación interactiva está en `/docs`.

Ejemplo de cuerpo para crear o actualizar un producto:

```json
{
  "nombre": "Cámara web HD",
  "precio": 34.90,
  "stock": 6
}
```

## 7. Construcción de la imagen y despliegue

Se requiere Docker con contenedores Linux y una versión de Compose que admita las opciones utilizadas. El primer inicio necesita conexión para descargar imágenes y dependencias. Los siguientes comandos se ejecutan desde la carpeta que contiene `docker-compose.yml`:

```bash
docker version
docker compose version
docker compose config --quiet
docker compose build backend
docker compose up -d --wait --wait-timeout 240
docker compose ps
docker compose exec -T backend python /pruebas/verificar.py
```

`build` produce la imagen `inventario-backend:local`. `up` crea y arranca los servicios, la red y los volúmenes que falten. La opción `--wait` espera al estado de salud definido. También se puede construir y arrancar en un solo comando:

```bash
docker compose up --build -d --wait --wait-timeout 240
```

En Windows, `INICIAR.bat` agrupa la validación, el despliegue y las pruebas. Si falta `.env`, lo crea desde la plantilla. Cuando las verificaciones terminan correctamente, abre el inventario.

| Recurso | Dirección predeterminada |
| --- | --- |
| Interfaz del inventario | [http://127.0.0.1:8000](http://127.0.0.1:8000) |
| Documentación de la API | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Salud del backend | [http://127.0.0.1:8000/salud](http://127.0.0.1:8000/salud) |
| Panel pgAdmin | [http://127.0.0.1:5050](http://127.0.0.1:5050) |

## 8. Conexión de pgAdmin con PostgreSQL

1. Abrir el panel e iniciar sesión con `PGADMIN_DEFAULT_EMAIL` y `PGADMIN_DEFAULT_PASSWORD` del archivo local.
2. Desplegar **Servers → Inventario local**. El archivo `servers.json` registra el host `postgres`, puerto `5432`, base `inventario` y usuario `postgres`.
3. Introducir `POSTGRES_PASSWORD` cuando se solicite la contraseña del servidor. El acceso al panel y el acceso a PostgreSQL utilizan credenciales distintas.
4. Abrir **Databases → inventario → Query Tool** y ejecutar:

```sql
SELECT id, nombre, precio, stock, precio * stock AS valor_total
FROM public.productos
ORDER BY id;
```

5. Crear un producto mediante la API o la interfaz y repetir la consulta para comprobar que aparece en la misma tabla.

El montaje de `/pgadmin4/servers.json` permite precargar la definición del servidor y `/var/lib/pgadmin` conserva el estado del panel. Son mecanismos documentados por pgAdmin para su despliegue en contenedores. [Documentación de pgAdmin](https://www.pgadmin.org/docs/pgadmin4/latest/container_deployment.html).

Si la conexión no aparece en un volumen ya configurado, se puede registrar manualmente con los datos anteriores. Dentro del contenedor de pgAdmin, `localhost` identifica al propio panel; por eso se usa `postgres` para llegar a la base. Si se cambia el nombre de la base o el administrador, también se deben ajustar esos campos en `servers.json`.

Como comprobación adicional, se incluye una prueba automatizada de la conexión y las consultas mediante Query Tool. Se ejecuta desde la raíz del proyecto, con los servicios activos:

```bash
python pruebas/verificar_pgadmin.py
```

Esta prueba opcional requiere Python 3 en el equipo anfitrión y utiliza únicamente su biblioteca estándar. Lee la configuración local en memoria y valida la comunicación con PostgreSQL a través de pgAdmin. El despliegue habitual con Docker no requiere instalar Python en el anfitrión.

## 9. Investigación y aplicación de multi-stage builds

Una construcción multi-stage utiliza varias instrucciones `FROM`: cada una comienza una etapa. `COPY --from` selecciona los archivos que deben pasar de una etapa a otra. Esto permite que las herramientas o archivos usados para preparar la aplicación no formen parte de la imagen final. Las etapas pueden nombrarse con `AS`, y una construcción puede seleccionar una etapa mediante `--target`. [Multi-stage builds de Docker](https://docs.docker.com/build/building/multi-stage/).

El proyecto aplica el siguiente diseño:

| Etapa | Base | Trabajo realizado |
| --- | --- | --- |
| `construccion` | `python:3.12-bookworm` | Crea `/opt/venv`, instala las dependencias y comprueba sus importaciones. |
| `ejecucion` | `python:3.12-slim-bookworm` | Copia el entorno y el código, y ejecuta Uvicorn con UID/GID 10001. |

Fragmento central del [Dockerfile completo](../Dockerfile):

```dockerfile
FROM python:3.12-bookworm AS construccion
WORKDIR /build
COPY requirements.txt .
RUN python -m venv --without-pip /opt/venv \
    && python -m pip --python /opt/venv install --no-cache-dir --no-compile \
       --only-binary=:all: -r requirements.txt \
    && /opt/venv/bin/python -c "import fastapi, fastapi_offline, psycopg, uvicorn"

FROM python:3.12-slim-bookworm AS ejecucion
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /servicio
COPY --from=construccion /opt/venv /opt/venv
COPY app/ ./app/
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Ambas etapas utilizan Python 3.12 y Debian Bookworm. Se instalan distribuciones binarias con `--only-binary=:all:`; esta práctica no compila extensiones desde código fuente. El entorno copiado no incluye su propio `pip`, aunque la imagen base de ejecución puede contener herramientas de Python propias.

`requirements.txt` se copia antes que `app/`. Así, cambiar únicamente la aplicación puede reutilizar la capa de dependencias. `.dockerignore` limita el contexto a los archivos necesarios. Ordenar las capas según la frecuencia de cambio y reducir el contexto son técnicas documentadas para aprovechar la caché. [Optimización de la caché de construcción](https://docs.docker.com/build/cache/optimize/).

### Comparación de tamaños

La referencia `Dockerfile.simple` utiliza la base completa en una sola etapa. Para comparar:

```bash
docker build -f Dockerfile.simple -t inventario-backend:simple .
docker compose build backend
docker image inspect inventario-backend:simple --format "{{.Size}}"
docker image inspect inventario-backend:local --format "{{.Size}}"
```

Los últimos comandos muestran bytes. La fórmula utilizada es:

```text
reducción (%) = 100 × (tamaño_simple − tamaño_multi_stage) / tamaño_simple
```

`COMPARAR.bat` automatiza el cálculo. La comparación mide el efecto conjunto del cambio a la base `slim` y de copiar selectivamente los archivos. No aísla el beneficio de añadir una segunda etapa: una imagen de una etapa también puede utilizar una base ligera.

El **14 de diciembre de 2026** se completaron ambas construcciones sobre **linux/amd64**, con Docker **29.9.2** y Docker Compose **5.6.1**. La medición mediante `docker image inspect` produjo estos valores:

| Versión | Imagen | Tamaño `.Size` en bytes | Tamaño en MiB |
| --- | --- | ---: | ---: |
| Una etapa, base completa | `inventario-backend:simple` | 1.516.058.737 | 1.445,83 |
| Dos etapas, base final `slim` | `inventario-backend:local` | 235.042.246 | 224,15 |

La reducción medida fue **84,50 %**. Se utilizó el campo `.Size` después de finalizar ambas construcciones; estos valores no corresponden a la columna comprimida `CONTENT SIZE` de `docker image ls`. Un MiB equivale a 1.048.576 bytes. Las versiones, los identificadores completos de las imágenes y la salida de los comandos están en [Entorno_Imagenes_Docker.txt](Entorno_Imagenes_Docker.txt).

## 10. Verificaciones y evidencias

### 10.1. Evidencias incluidas en el ZIP original

El archivo [Resultados.txt](Resultados.txt) identifica una ejecución **nativa en Linux**, con PostgreSQL, pgAdmin y FastAPI funcionando directamente. Incluye validación de Compose sin iniciar contenedores. Las capturas siguientes pertenecen a esa ejecución anterior; documentan la aplicación y sus consultas, pero no demuestran por sí mismas un despliegue Docker.

| Comprobación registrada | Resultado del archivo original |
| --- | --- |
| Panel pgAdmin por HTTP | Responde. |
| Backend conectado a PostgreSQL | Correcto. |
| Crear, listar, consultar, editar y eliminar | Códigos 201, 200 y 204 esperados. |
| Consulta SQL tras la edición | Confirma los cambios realizados por la API. |
| Nombre vacío, stock negativo y precio con tres decimales | Respuestas 422 sin modificar el registro válido. |
| Consulta de un producto eliminado | Respuesta 404. |
| Parada de PostgreSQL | `/salud` devuelve 503. |
| Reinicio del PostgreSQL nativo | Se conserva el registro de prueba. |

![Interfaz del inventario incluida en el ZIP](Inventario.png)

*Figura 1. Interfaz del inventario en la ejecución nativa anterior.*

![Documentación Swagger incluida en el ZIP](Swagger.png)

*Figura 2. Documentación interactiva de la API en la ejecución nativa anterior.*

![Consulta de productos desde pgAdmin incluida en el ZIP](Consulta_pgAdmin.png)

*Figura 3. Query Tool muestra cuatro productos, sus precios, stock y valor por producto. Corresponde a la ejecución nativa anterior.*

Los datos iniciales suman cuatro productos, 42 unidades y USD 1.859,80. Es el resultado de los registros de demostración, no una medición de rendimiento.

### 10.2. Verificación del despliegue Docker

El **14 de diciembre de 2026** se ejecutó la práctica en **Windows con Docker Desktop**, utilizando contenedores **Linux/amd64**, Docker **29.9.2** y Docker Compose **5.6.1**. Se construyeron las imágenes y se levantaron PostgreSQL, pgAdmin y el backend. Los registros siguientes corresponden a esta ejecución real en Docker:

| Comprobación | Resultado observado | Evidencia |
| --- | --- | --- |
| Construcción y arranque | Construcción finalizada; los tres servicios alcanzan el estado de salud esperado. | [Construccion_Docker.txt](Construccion_Docker.txt) |
| Estado de los contenedores | `backend`, `pgadmin` y `postgres` aparecen como `healthy`. | [Estado_Docker.txt](Estado_Docker.txt) |
| Recursos del proyecto | Dos volúmenes con controlador `local` y red `bridge` con tres contenedores conectados. | [Estado_Docker.txt](Estado_Docker.txt) |
| CRUD desde el backend | POST 201, GET 200, PUT 200 y DELETE 204; una consulta SQL confirma los cambios. | [Verificacion_CRUD_Docker.txt](Verificacion_CRUD_Docker.txt) |
| Validaciones de la API | Tres entradas inválidas devuelven 422 sin modificar el registro; consultar el producto eliminado devuelve 404. | [Verificacion_CRUD_Docker.txt](Verificacion_CRUD_Docker.txt) |
| Conexión de pgAdmin a PostgreSQL | Inicio de sesión correcto y conexión real del panel a `postgres:5432`. | [Verificacion_pgAdmin_Docker.txt](Verificacion_pgAdmin_Docker.txt) |
| Consulta mediante Query Tool | Base `inventario`: cuatro productos, 42 unidades y valor total de USD 1.859,80. | [Verificacion_pgAdmin_Docker.txt](Verificacion_pgAdmin_Docker.txt) |
| Comparación de imágenes | De 1.445,83 MiB a 224,15 MiB: reducción medida de 84,50 %. | [Entorno_Imagenes_Docker.txt](Entorno_Imagenes_Docker.txt) |

El CRUD se verificó ejecutando `pruebas/verificar.py` dentro del contenedor del backend. La conexión del panel se comprobó por separado con `pruebas/verificar_pgadmin.py`: la consulta se envió por HTTP a Query Tool y pgAdmin consultó PostgreSQL. Así, el resultado demuestra una conexión funcional con la base, además de la respuesta HTTP del panel. Las pruebas de CRUD eliminaron únicamente su producto temporal; la comprobación de pgAdmin no modificó productos.

Estas evidencias son registros de ejecución. Los archivos PNG de la sección 10.1 siguen correspondiendo a las pruebas nativas anteriores y no se presentan como capturas de este despliegue Docker.

### 10.3. Procedimiento para comprobar persistencia en Docker

**Resultado comprobado el 14 de diciembre de 2026:** después de `docker compose down` y `up`, PostgreSQL tenía un nuevo ID de contenedor y el producto temporal con ID `6` conservó su nombre, precio `3.25` y stock `1`. Los tres servicios regresaron al estado `healthy` y se eliminó únicamente ese registro de prueba. Véase [Persistencia_Docker.txt](Persistencia_Docker.txt).

La prueba está automatizada en PowerShell. Desde la raíz del proyecto:

```powershell
.\pruebas\persistencia.ps1
```

Si se cambió el puerto del backend, se indica la dirección correspondiente mediante `-Api`, por ejemplo `-Api http://127.0.0.1:8001`. El script crea un producto temporal, detiene y recrea los contenedores, confirma que el ID del contenedor de PostgreSQL cambió y compara el ID, nombre, precio y stock del producto antes y después. Finalmente elimina su registro de prueba.

También puede comprobarse manualmente:

1. Crear un producto identificable y anotar su ID.
2. Ejecutar los comandos siguientes, sin eliminar los volúmenes:

```bash
docker compose down
docker compose up -d --wait --wait-timeout 240
docker compose ps
```

3. Consultar el mismo ID desde la API y desde pgAdmin. El resultado esperado es que mantenga nombre, precio y stock.
4. Comprobar también que pgAdmin conserva la definición del servidor.
5. Eliminar únicamente el producto creado para esta prueba.

`docker compose down -v` elimina los volúmenes del proyecto y, por tanto, no corresponde a esta prueba de conservación. Para el cierre habitual se usa `docker compose down` o `DETENER.bat`.

## 11. Conclusiones

La entrega define los tres servicios, una red compartida, dos volúmenes persistentes y un backend con CRUD sobre una tabla. Los archivos de configuración y los scripts reúnen en un procedimiento repetible la preparación, construcción, puesta en marcha y verificación del entorno local.

La versión multi-stage separa la preparación de dependencias de la ejecución y utiliza una base final más pequeña. La medición real redujo el tamaño de 1.445,83 MiB a 224,15 MiB, equivalente a 84,50 %. Este resultado combina la construcción por etapas con el cambio de la base completa a `slim`.

Las pruebas Docker confirmaron el arranque saludable de los tres servicios, las operaciones CRUD, las validaciones de la API y la consulta de PostgreSQL mediante Query Tool de pgAdmin. La red y los dos volúmenes se crearon correctamente. La conservación de los datos después de recrear contenedores se verifica mediante el procedimiento específico de la sección 10.3; el estado `healthy` por sí solo no demuestra esa persistencia.

## 12. Referencias

Documentación oficial consultada el 14 de diciembre de 2026:

1. Docker. [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/).
2. Docker. [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/).
3. Docker. [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).
4. Docker. [Volumes](https://docs.docker.com/engine/storage/volumes/).
5. Docker. [Set, use, and manage variables with interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).
6. Docker. [Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/).
7. PostgreSQL Docker Community. [Imagen oficial de PostgreSQL](https://hub.docker.com/_/postgres).
8. pgAdmin Development Team. [Container Deployment](https://www.pgadmin.org/docs/pgadmin4/latest/container_deployment.html).
