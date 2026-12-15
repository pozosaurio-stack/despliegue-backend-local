"""Verifica los servicios y ejercita el CRUD con un producto temporal."""

import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import psycopg


API = os.getenv("URL_API_PRUEBA", "http://127.0.0.1:8000")
PANEL = os.getenv("URL_PGADMIN_PRUEBA", "http://pgadmin:8080")
RUTA = "/api/productos"


def comprobar(condicion, mensaje):
    if not condicion:
        raise RuntimeError(mensaje)
    print("[OK]", mensaje)


def solicitar(metodo, ruta, codigo, datos=None):
    cuerpo = None if datos is None else json.dumps(datos).encode()
    peticion = Request(API + ruta, data=cuerpo, method=metodo,
                       headers={"Content-Type": "application/json"})
    try:
        resultado = urlopen(peticion, timeout=10)
    except HTTPError as error:
        resultado = error
    with resultado:
        contenido = resultado.read()
        if resultado.status != codigo:
            raise RuntimeError(
                f"{metodo} {ruta} devolvió {resultado.status}, se esperaba {codigo}. "
                f"{contenido.decode()[:250]}"
            )
        return json.loads(contenido) if contenido else None


def prueba():
    with urlopen(PANEL + "/misc/ping", timeout=10) as respuesta:
        comprobar(respuesta.read().strip() == b"PING", "pgAdmin responde por HTTP")
    estado = solicitar("GET", "/salud", 200)
    comprobar(estado["postgresql"] == "conectado", "Backend conectado a PostgreSQL")
    nombre = f"Prueba {uuid4().hex[:10]}"
    datos = {"nombre": nombre, "precio": 19.75, "stock": 4}
    creado = solicitar("POST", RUTA, 201, datos)
    ruta = f"{RUTA}/{creado['id']}"
    borrado = False
    try:
        comprobar(creado == {"id": creado["id"], **datos}, "POST 201 crea un producto")
        comprobar(creado in solicitar("GET", RUTA, 200), "GET 200 lista el producto creado")
        comprobar(solicitar("GET", ruta, 200) == creado, "GET 200 consulta por ID")
        cambios = {"nombre": nombre + " actualizado", "precio": 21.90, "stock": 0}
        actualizado = solicitar("PUT", ruta, 200, cambios)
        comprobar(actualizado == {"id": creado["id"], **cambios}, "PUT 200 actualiza los datos")
        with psycopg.connect(connect_timeout=4) as conexion:
            fila = conexion.execute(
                "SELECT nombre, precio, stock FROM public.productos WHERE id = %s",
                (creado["id"],),
            ).fetchone()
            comprobar(fila and fila[0] == cambios["nombre"] and str(fila[1]) == "21.90"
                      and fila[2] == 0, "PostgreSQL conserva los cambios de la API")
        for invalido in [{"stock": -1}, {"precio": 0.123}, {"nombre": "   "}]:
            solicitar("PUT", ruta, 422, datos | invalido)
        comprobar(solicitar("GET", ruta, 200) == actualizado,
                  "HTTP 422 rechaza tres entradas inválidas sin modificar el registro")
        solicitar("DELETE", ruta, 204)
        borrado = True
        error = solicitar("GET", ruta, 404)
        comprobar(error["detail"] == "Producto no encontrado.",
                  "DELETE 204 elimina el producto y GET devuelve 404")
    finally:
        if not borrado:
            solicitar("DELETE", ruta, 204)
    print("Pruebas completadas. Se eliminó únicamente el producto temporal.")


if __name__ == "__main__":
    prueba()
