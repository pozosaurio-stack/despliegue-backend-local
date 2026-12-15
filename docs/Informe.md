# Semana 8: despliegue de un backend con Docker

**Estudiante:** Pedro Pozo<br>
**Fecha:** 14 de diciembre de 2026<br>
**Proyecto:** Inventario de productos con PostgreSQL y pgAdmin

## 1. Objetivo de la práctica

El objetivo fue levantar una aplicación de inventario en un entorno local usando Docker Compose. El proyecto tiene tres servicios: el backend recibe las solicitudes, PostgreSQL guarda los productos y pgAdmin permite revisar la base de datos. La aplicación usa Python 3.12, FastAPI y Psycopg.

Además de comprobar el CRUD, se revisó qué pasa con los datos al eliminar y volver a crear los contenedores. Para la parte de optimización se construyeron dos imágenes del backend: una con un Dockerfile de una etapa y otra con multi-stage. Al final se compararon sus tamaños.

## 2. Aplicación y base de datos

El inventario permite registrar un producto, consultar sus datos, editarlo y eliminarlo. El código del backend está en [app/main.py](../app/main.py) y la interfaz en [app/static](../app/static/).

La base se llama `inventario` y el CRUD trabaja sobre una sola tabla, `public.productos`:

| Campo | Tipo | Uso |
| --- | --- | --- |
| `id` | Entero, identidad y clave primaria | Se genera al crear el producto. |
| `nombre` | `varchar(100)` | Nombre del producto; no puede quedar vacío. |
| `precio` | `numeric(10,2)` | Precio con dos decimales y sin valores negativos. |
| `stock` | Entero | Existencias entre 0 y 1.000.000. |

El archivo [01_inventario.sql](../db/01_inventario.sql) crea la tabla y carga cuatro productos de ejemplo. También crea `inventario_api`, el usuario del backend, con permisos para consultar y modificar esa tabla. Así, la aplicación no utiliza la cuenta administradora de PostgreSQL.

FastAPI valida los datos recibidos y Psycopg ejecuta las consultas con parámetros. Por ejemplo, para buscar un producto se usa `WHERE id = %s` y el identificador se envía por separado, en lugar de unirlo al texto SQL.

| Acción | Solicitud | Respuesta correcta |
| --- | --- | --- |
| Crear | `POST /api/productos` | 201 y producto creado. |
| Listar | `GET /api/productos` | 200 y lista de productos. |
| Consultar por ID | `GET /api/productos/{id}` | 200 y datos del producto. |
| Editar | `PUT /api/productos/{id}` | 200 y datos actualizados. |
| Eliminar | `DELETE /api/productos/{id}` | 204, sin contenido. |
| Revisar la conexión | `GET /salud` | 200 si se puede consultar la tabla. |

Para crear o editar un producto se envía un JSON como este:

```json
{
  "nombre": "Cámara web HD",
  "precio": 34.90,
  "stock": 6
}
```

Los datos inválidos devuelven 422. Si el ID no existe, la respuesta es 404. El backend también tiene un manejador que devuelve 503 ante errores de conexión con PostgreSQL.

## 3. Configuración de Docker Compose

El archivo [docker-compose.yml](../docker-compose.yml) contiene los tres servicios:

| Servicio | Imagen | Acceso |
| --- | --- | --- |
| `postgres` | `postgres:17-bookworm` | Puerto 5432 dentro de la red de Docker. |
| `pgadmin` | `dpage/pgadmin4:9.14` | `http://127.0.0.1:5050` |
| `backend` | `inventario-backend:local` | `http://127.0.0.1:8000` |

La red compartida se llama `inventario` y usa el controlador `bridge`. El backend y pgAdmin se conectan al host `postgres`, que es el nombre del servicio. No se utiliza `localhost` para esa conexión, porque dentro de cada contenedor esa dirección apunta al propio contenedor. Compose permite encontrar los servicios por nombre. [Redes de Compose](https://docs.docker.com/compose/how-tos/networking/).

```mermaid
flowchart LR
    N[Navegador] -->|8000| B[Backend]
    N -->|5050| A[pgAdmin]
    B -->|postgres:5432| P[PostgreSQL]
    A -->|postgres:5432| P
    P --- V[(datos_postgres)]
    A --- W[(datos_pgadmin)]
```

Para conservar los datos se definieron dos volúmenes:

| Volumen | Ruta en el contenedor | Qué guarda |
| --- | --- | --- |
| `datos_postgres` | `/var/lib/postgresql/data` | La base de datos. |
| `datos_pgadmin` | `/var/lib/pgadmin` | La configuración de pgAdmin. |

Los volúmenes permanecen después de retirar los contenedores con `docker compose down`. Esto permite volver a levantar el proyecto sin empezar con una base vacía. [Volúmenes de Docker](https://docs.docker.com/engine/storage/volumes/).

El script SQL se monta en `/docker-entrypoint-initdb.d/01_inventario.sql`. PostgreSQL lo ejecuta al inicializar un directorio de datos vacío. Si el volumen ya contiene una base, editar ese archivo no vuelve a aplicar los cambios automáticamente. [Imagen oficial de PostgreSQL](https://hub.docker.com/_/postgres).

También se configuraron comprobaciones de salud. El backend y pgAdmin esperan a que PostgreSQL esté `healthy` mediante `depends_on` y `condition: service_healthy`. La comprobación de PostgreSQL consulta la tabla usando el usuario de la aplicación. [Orden de inicio de los servicios](https://docs.docker.com/compose/how-tos/startup-order/).

### Variables de entorno

Las variables están separadas del código en `.env`. Ese archivo queda fuera de Git; el repositorio incluye [.env.example](../.env.example) para preparar la configuración local. Desde PowerShell:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

En Linux o macOS se puede usar `test -f .env || cp .env.example .env`.

| Variables | Para qué se usan |
| --- | --- |
| `POSTGRES_DB` | Nombre de la base: `inventario`. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | Acceso del administrador de PostgreSQL. |
| `API_DB_USER`, `API_DB_PASSWORD` | Acceso del backend a la base. |
| `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD` | Inicio de sesión en pgAdmin. |
| `API_PORT`, `PGADMIN_PORT` | Puertos locales; por defecto, 8000 y 5050. |

Compose toma los valores de `.env` para completar las expresiones `${VARIABLE}`. El apartado `environment` indica cuáles recibe cada contenedor. En el backend se asignan a las variables `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` y `PGPASSWORD`, que utiliza Psycopg. [Variables de entorno en Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).

Las claves de la plantilla son de demostración. Cambiarlas en `.env` después del primer inicio no cambia por sí solo las contraseñas que ya están guardadas en los volúmenes.

## 4. Construcción y arranque

La prueba se realizó en Windows con Docker Desktop, usando contenedores Linux/amd64. Las versiones fueron Docker 29.9.2 y Compose 5.6.1. Para iniciar el proyecto hay que tener activo el motor de Docker y ejecutar lo siguiente desde la carpeta del proyecto:

```bash
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 240
docker compose ps
```

El primer comando revisa la configuración. El segundo construye el backend y levanta los servicios; `--wait` espera a que estén listos. El tercero permite consultar su estado. Para construir solo la imagen se puede ejecutar `docker compose build backend`.

El primer arranque tardó varios minutos por la descarga de imágenes y la inicialización de pgAdmin. Al terminar, los tres servicios aparecieron como `healthy`. La salida quedó guardada en [Construccion_Docker.txt](Construccion_Docker.txt) y [Estado_Docker.txt](Estado_Docker.txt).

La interfaz está en [localhost:8000](http://127.0.0.1:8000), la documentación interactiva en [/docs](http://127.0.0.1:8000/docs) y pgAdmin en [localhost:5050](http://127.0.0.1:5050). Los puertos publicados están limitados a la propia computadora.

En Windows también se puede ejecutar [INICIAR.bat](../INICIAR.bat), que prepara `.env` si falta, levanta los servicios y ejecuta la prueba del CRUD. [DETENER.bat](../DETENER.bat) los detiene conservando los volúmenes.

## 5. Conexión desde pgAdmin

Para revisar la tabla desde el panel:

1. Entrar en `http://127.0.0.1:5050` con el correo y la clave definidos en `.env`.
2. Abrir **Servers → Inventario local**. La conexión se carga desde [servers.json](../pgadmin/servers.json).
3. Introducir la contraseña de PostgreSQL cuando se solicite. Es distinta de la contraseña del panel.
4. Abrir **Databases → inventario → Query Tool** y ejecutar:

```sql
SELECT id, nombre, precio, stock, precio * stock AS valor_total
FROM public.productos
ORDER BY id;
```

La conexión usa host `postgres`, puerto `5432`, base `inventario` y usuario `postgres`. Si se cambia el nombre de la base o del administrador, también hay que actualizar `servers.json`. La documentación de pgAdmin explica cómo cargar ese archivo y conservar la configuración del panel. [Despliegue de pgAdmin en contenedores](https://www.pgadmin.org/docs/pgadmin4/latest/container_deployment.html).

La comprobación automática de esta conexión se hizo con [verificar_pgadmin.py](../pruebas/verificar_pgadmin.py). El script inicia sesión y envía una consulta a Query Tool; por tanto, es pgAdmin quien consulta PostgreSQL. El resultado fue de **4 productos, 42 unidades y USD 1.859,80**. La salida está en [Verificacion_pgAdmin_Docker.txt](Verificacion_pgAdmin_Docker.txt).

Para repetir esta comprobación se necesita Python 3 en el equipo anfitrión, sin instalar paquetes adicionales:

```bash
python pruebas/verificar_pgadmin.py
```

## 6. Dockerfile y construcción multi-stage

La técnica multi-stage permite dividir la construcción en varias etapas. Cada `FROM` empieza una etapa y `COPY --from` copia los archivos necesarios de una a otra. Esto sirve para dejar fuera de la imagen final herramientas y archivos que solo se necesitan durante la preparación. [Documentación de multi-stage builds](https://docs.docker.com/build/building/multi-stage/).

El [Dockerfile](../Dockerfile) del proyecto tiene dos etapas:

- **`construccion`:** usa `python:3.12-bookworm`, crea el entorno `/opt/venv` e instala las dependencias.
- **`ejecucion`:** usa `python:3.12-slim-bookworm` y recibe el entorno preparado y el código de la aplicación.

Estas son las instrucciones que conectan ambas etapas:

```dockerfile
FROM python:3.12-bookworm AS construccion
# Preparación de /opt/venv e instalación de requirements.txt.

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

El fragmento resume la preparación del entorno; el archivo enlazado contiene todas las instrucciones de instalación. Las dos etapas usan Python 3.12 y Debian Bookworm. Las dependencias se instalan como paquetes binarios y el backend se ejecuta con un usuario distinto de root.

`requirements.txt` se copia antes que `app/`, para poder reutilizar la instalación de dependencias cuando solo cambia el código. El archivo [.dockerignore](../.dockerignore) limita los archivos enviados a la construcción. Ambas medidas ayudan a aprovechar la caché. [Caché de construcción](https://docs.docker.com/build/cache/optimize/).

### Comparación de las imágenes

Se utilizó [Dockerfile.simple](../Dockerfile.simple), que tiene una sola etapa y mantiene la base completa, como referencia:

```bash
docker build -f Dockerfile.simple -t inventario-backend:simple .
docker compose build backend
docker image inspect inventario-backend:simple --format "{{.Size}}"
docker image inspect inventario-backend:local --format "{{.Size}}"
```

Después de completar las dos construcciones se obtuvieron estos tamaños:

| Imagen | Bytes, campo `.Size` | MiB |
| --- | ---: | ---: |
| `inventario-backend:simple` | 1.516.058.737 | 1.445,83 |
| `inventario-backend:local` | 235.042.246 | 224,15 |

La reducción fue de **84,50 %**, calculada con `100 × (simple − multi-stage) / simple`. Un MiB equivale a 1.048.576 bytes. Se usó `.Size`, no la columna comprimida `CONTENT SIZE`.

El ahorro combina dos cambios: la copia selectiva entre etapas y el uso de la base `slim`. Por eso no se puede atribuir todo el porcentaje a multi-stage. Los comandos y los identificadores de las imágenes están en [Entorno_Imagenes_Docker.txt](Entorno_Imagenes_Docker.txt). [COMPARAR.bat](../COMPARAR.bat) permite repetir la comparación en Windows.

## 7. Pruebas y resultados

### CRUD

La prueba se ejecutó dentro del backend:

```bash
docker compose exec -T backend python /pruebas/verificar.py
```

Se creó un producto temporal, se consultó por ID y en la lista, se modificó y luego se eliminó. Una consulta SQL confirmó que la edición se guardó en PostgreSQL. También se probaron un nombre vacío, un stock negativo y un precio con tres decimales.

| Prueba | Resultado |
| --- | --- |
| Crear, consultar, editar y eliminar | Respuestas 201, 200 y 204 según la operación. |
| Entradas inválidas | Respuesta 422, sin modificar el registro válido. |
| Consultar el producto eliminado | Respuesta 404. |
| Conexión del backend con la base | Correcta. |

El registro completo está en [Verificacion_CRUD_Docker.txt](Verificacion_CRUD_Docker.txt). Al terminar se eliminó el producto de prueba.

### Persistencia

Para comprobar los volúmenes se ejecutó [persistencia.ps1](../pruebas/persistencia.ps1):

```powershell
.\pruebas\persistencia.ps1
```

El script creó un producto y ejecutó `docker compose down`, seguido de `docker compose up -d --wait --wait-timeout 240`. Después comprobó que el contenedor de PostgreSQL tenía otro ID y que el registro seguía en la base.

El producto con ID **6** conservó su nombre, precio **3,25** y stock **1**. Los tres servicios volvieron a quedar `healthy`. Al finalizar se borró ese registro temporal. La salida está en [Persistencia_Docker.txt](Persistencia_Docker.txt).

En esta prueba no se utilizó `down -v`, porque esa opción elimina los volúmenes. Si el backend usa otro puerto, el script admite `-Api http://127.0.0.1:8001`.

### Capturas de la aplicación

Estas capturas corresponden a una ejecución anterior de los servicios directamente en Linux, registrada en [Resultados.txt](Resultados.txt). Muestran la interfaz y las consultas. Las comprobaciones de Docker de esta práctica están en los registros enlazados en las secciones anteriores.

![Interfaz del inventario](Inventario.png)

*Inventario de productos.*

![Documentación interactiva de la API](Swagger.png)

*Operaciones disponibles en Swagger.*

![Consulta de productos en pgAdmin](Consulta_pgAdmin.png)

*Consulta de la tabla de productos desde pgAdmin.*

## 8. Conclusiones

El proyecto se pudo levantar con Docker Compose y los tres servicios se comunicaron por la red configurada. El CRUD funcionó tanto para las operaciones correctas como para los casos de validación probados. La consulta desde pgAdmin confirmó el acceso a la misma base de datos.

La prueba de persistencia mostró que los registros no dependen de que se conserve el mismo contenedor: al recrear PostgreSQL, el producto siguió disponible en el volumen. Para repetir la práctica sin perder los datos hay que conservar esos volúmenes.

La imagen final pasó de 1.445,83 MiB a 224,15 MiB. Usar una base más pequeña y copiar solo el entorno necesario redujo el tamaño sin impedir que el backend ejecutara las operaciones comprobadas.

## 9. Fuentes consultadas

Consultadas el 14 de diciembre de 2026:

- Docker: [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/), [caché](https://docs.docker.com/build/cache/optimize/) y [volúmenes](https://docs.docker.com/engine/storage/volumes/).
- Docker Compose: [redes](https://docs.docker.com/compose/how-tos/networking/), [orden de inicio](https://docs.docker.com/compose/how-tos/startup-order/) y [variables de entorno](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).
- [Imagen oficial de PostgreSQL](https://hub.docker.com/_/postgres).
- pgAdmin: [Container Deployment](https://www.pgadmin.org/docs/pgadmin4/latest/container_deployment.html).
