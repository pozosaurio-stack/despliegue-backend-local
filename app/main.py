"""CRUD de productos con FastAPI y PostgreSQL."""

from decimal import Decimal
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import HTTPException, Path as Ruta, Response, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi_offline import FastAPIOffline
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DatosProducto(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    nombre: str = Field(min_length=1, max_length=100, examples=["Cámara web"])
    precio: Decimal = Field(ge=0, le=Decimal("99999999.99"), max_digits=10,
                            decimal_places=2, examples=[34.90])
    stock: int = Field(strict=True, ge=0, le=1_000_000, examples=[6])

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, valor: str) -> str:
        if "\x00" in valor:
            raise ValueError("El nombre contiene un carácter no válido.")
        return valor


class Producto(BaseModel):
    id: int
    nombre: str
    precio: float  # La API publica un número JSON. En la BD es NUMERIC(10,2).
    stock: int


IdProducto = Annotated[int, Ruta(ge=1, le=2_147_483_647)]
ESTATICOS = Path(__file__).parent / "static"
app = FastAPIOffline(
    redoc_url=None,
    title="Inventario de productos",
    description="Registro de productos, precios en dólares y existencias.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


def conectar():
    # Psycopg obtiene PGHOST, PGPORT, PGDATABASE, PGUSER y PGPASSWORD del entorno.
    return psycopg.connect(connect_timeout=3, row_factory=dict_row)


@app.exception_handler(psycopg.OperationalError)
def sin_conexion(request, exc):
    return JSONResponse(status_code=503, content={
        "detail": "No se pudo conectar con PostgreSQL. Revisa el servicio postgres."
    })


def exigir_producto(fila):
    if fila is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")
    return fila


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/salud", tags=["Estado"], summary="Comprobar la conexión y la tabla")
def salud():
    with conectar() as db:
        db.execute("SELECT id FROM public.productos LIMIT 1")
    return {"estado": "ok", "postgresql": "conectado"}


@app.get("/api/productos", response_model=list[Producto], tags=["Productos"])
def listar_productos():
    with conectar() as db:
        return db.execute(
            "SELECT id, nombre, precio, stock FROM public.productos ORDER BY id"
        ).fetchall()


@app.get("/api/productos/{id}", response_model=Producto, tags=["Productos"])
def obtener_producto(id: IdProducto):
    with conectar() as db:
        fila = db.execute(
            "SELECT id, nombre, precio, stock FROM public.productos WHERE id = %s",
            (id,),
        ).fetchone()
    return exigir_producto(fila)


@app.post("/api/productos", response_model=Producto,
          status_code=status.HTTP_201_CREATED, tags=["Productos"])
def crear_producto(datos: DatosProducto, response: Response):
    with conectar() as db:
        fila = db.execute(
            """INSERT INTO public.productos (nombre, precio, stock)
               VALUES (%s, %s, %s) RETURNING id, nombre, precio, stock""",
            (datos.nombre, datos.precio, datos.stock),
        ).fetchone()
    response.headers["Location"] = f"/api/productos/{fila['id']}"
    return fila


@app.put("/api/productos/{id}", response_model=Producto, tags=["Productos"])
def actualizar_producto(id: IdProducto, datos: DatosProducto):
    with conectar() as db:
        fila = db.execute(
            """UPDATE public.productos SET nombre = %s, precio = %s, stock = %s
               WHERE id = %s RETURNING id, nombre, precio, stock""",
            (datos.nombre, datos.precio, datos.stock, id),
        ).fetchone()
    return exigir_producto(fila)


@app.delete("/api/productos/{id}", status_code=status.HTTP_204_NO_CONTENT,
            tags=["Productos"])
def eliminar_producto(id: IdProducto):
    with conectar() as db:
        fila = db.execute(
            "DELETE FROM public.productos WHERE id = %s RETURNING id", (id,)
        ).fetchone()
    exigir_producto(fila)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
