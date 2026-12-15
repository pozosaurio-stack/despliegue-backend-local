"""Comprueba PostgreSQL mediante la sesion HTTP y Query Tool de pgAdmin 9.14.

Ejecutar desde el anfitrion: python pruebas/verificar_pgadmin.py
Solo usa la biblioteca estandar. Lee .env en memoria y no guarda credenciales,
cookies, tokens ni respuestas de autenticacion en las evidencias.

Rutas contrastadas con el codigo oficial de pgAdmin, etiqueta REL-9_14:
https://github.com/pgadmin-org/pgadmin4/blob/REL-9_14/web/pgadmin/authenticate/__init__.py
https://github.com/pgadmin-org/pgadmin4/blob/REL-9_14/web/pgadmin/browser/server_groups/servers/__init__.py
https://github.com/pgadmin-org/pgadmin4/blob/REL-9_14/web/pgadmin/tools/sqleditor/__init__.py
Estas rutas sirven a la interfaz web; pueden cambiar entre versiones de pgAdmin.
"""

import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener


RAIZ = Path(__file__).resolve().parents[1]
EVIDENCIA = RAIZ / "docs" / "Verificacion_pgAdmin_Docker.txt"


def leer_variables():
    """Lee los valores literales del .env de esta practica sin mostrarlos."""
    variables = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        clave, separador, valor = linea.partition("=")
        if not separador:
            raise RuntimeError("El archivo .env contiene una linea sin asignacion.")
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        else:
            valor = valor.split(" #", 1)[0].rstrip()
        variables[clave.strip()] = valor
    for clave in variables:
        variables[clave] = os.environ.get(clave, variables[clave])
    for clave in ("PGADMIN_DEFAULT_EMAIL", "PGADMIN_DEFAULT_PASSWORD",
                  "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_USER"):
        if not variables.get(clave):
            raise RuntimeError(f"Falta la variable {clave}.")
    return variables


class Panel:
    def __init__(self, puerto):
        self.base = f"http://127.0.0.1:{puerto}"
        self.csrf = ""
        # El trafico de prueba permanece en localhost, sin proxies del sistema.
        self.cliente = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def solicitar(self, metodo, ruta, datos=None, formulario=False):
        destino = urljoin(self.base, ruta)
        if urlsplit(destino).netloc != urlsplit(self.base).netloc:
            raise RuntimeError("pgAdmin devolvio una ruta fuera del panel local.")
        cabeceras = {"User-Agent": "Verificacion-pgAdmin-local/1.0"}
        cuerpo = None
        if self.csrf:
            cabeceras["X-pgA-CSRFToken"] = self.csrf
        if datos is not None:
            contenido = urlencode(datos) if formulario else json.dumps(datos)
            cuerpo = contenido.encode("utf-8")
            cabeceras["Content-Type"] = (
                "application/x-www-form-urlencoded" if formulario else "application/json"
            )
        peticion = Request(destino, data=cuerpo, headers=cabeceras, method=metodo)
        try:
            with self.cliente.open(peticion, timeout=20) as respuesta:
                return respuesta.read().decode("utf-8"), respuesta.geturl()
        except HTTPError as error:
            # No incluir el cuerpo de error: puede contener datos de la sesion.
            raise RuntimeError(f"HTTP {error.code} en {metodo} {urlsplit(destino).path}") from None
        except URLError:
            raise RuntimeError("No se pudo acceder al panel local de pgAdmin.") from None

    def json(self, metodo, ruta, datos=None):
        texto, destino = self.solicitar(metodo, ruta, datos)
        if "login" in urlsplit(destino).path:
            raise RuntimeError("pgAdmin no acepto la sesion de autenticacion.")
        try:
            respuesta = json.loads(texto)
        except json.JSONDecodeError:
            raise RuntimeError("pgAdmin no devolvio la respuesta JSON esperada.") from None
        if respuesta.get("success") != 1:
            raise RuntimeError(f"pgAdmin rechazo la operacion {metodo} {ruta}.")
        return respuesta["data"] if respuesta.get("data") is not None else respuesta.get("result")

    def iniciar_sesion(self, variables):
        pagina, _ = self.solicitar("GET", "/login")
        # pgAdmin 9.14 entrega estas propiedades JSON a su formulario React.
        def propiedad(nombre):
            patron = r'"' + nombre + r'"\s*:\s*("(?:\\.|[^"\\])*")'
            coincidencia = re.search(patron, pagina)
            if not coincidencia:
                raise RuntimeError(f"No se encontro {nombre} en la pagina de acceso.")
            return json.loads(coincidencia.group(1))

        self.csrf = propiedad("csrfToken")
        self.solicitar("POST", propiedad("loginUrl"), {
            "email": variables["PGADMIN_DEFAULT_EMAIL"],
            "password": variables["PGADMIN_DEFAULT_PASSWORD"],
            "csrf_token": self.csrf,
            "language": "en",
            "internal_button": "Login",
        }, formulario=True)
        return self.json("GET", "/browser/nodes/")


def verificar(registrar):
    variables = leer_variables()
    puerto = int(variables.get("PGADMIN_PORT", "5050"))
    if not 1 <= puerto <= 65535:
        raise RuntimeError("PGADMIN_PORT debe ser un puerto valido.")
    panel = Panel(puerto)
    texto, _ = panel.solicitar("GET", "/misc/ping")
    if texto.strip() != "PING":
        raise RuntimeError("La respuesta de salud de pgAdmin no es PING.")
    registrar("[OK] pgAdmin responde por HTTP en el puerto local configurado.")
    grupos = panel.iniciar_sesion(variables)
    registrar("[OK] Inicio de sesion en pgAdmin con autenticacion y CSRF.")

    candidatos = []
    for grupo in grupos:
        if grupo.get("_type") == "server_group":
            gid = int(grupo["_id"])
            for servidor in panel.json("GET", f"/browser/server_group/children/{gid}"):
                if servidor.get("host") == "postgres" and servidor.get("port") == 5432:
                    candidatos.append((gid, int(servidor["_id"])))
    if len(candidatos) != 1:
        raise RuntimeError("Se esperaba una conexion registrada hacia postgres:5432.")
    gid, sid = candidatos[0]
    ruta_conexion = f"/browser/server/connect/{gid}/{sid}"
    conexion = panel.json("POST", ruta_conexion, {
        "password": variables["POSTGRES_PASSWORD"], "save_password": False,
    })
    if not conexion.get("connected") or conexion.get("db") != variables["POSTGRES_DB"]:
        raise RuntimeError("pgAdmin no confirmo conexion a la base esperada.")
    transaccion = None
    try:
        estado = panel.json("GET", ruta_conexion)
        if not estado.get("connected"):
            raise RuntimeError("La comprobacion posterior no encontro la conexion activa.")
        registrar("[OK] pgAdmin conecta realmente a PostgreSQL por postgres:5432.")
        registrar(f"Version numerica PostgreSQL informada por pgAdmin: {conexion['version']}")
        transaccion = secrets.randbelow(900_000_000) + 100_000_000
        panel.json("POST", f"/sqleditor/initialize/sqleditor/{transaccion}/{gid}/{sid}", {
            "dbname": variables["POSTGRES_DB"],
            "user": variables["POSTGRES_USER"],
            "role": None,
            "password": variables["POSTGRES_PASSWORD"],
        })
        consulta = (
            "SELECT json_build_object('base', current_database(), 'usuario', current_user, "
            "'productos', COUNT(*), 'unidades', COALESCE(SUM(stock), 0), "
            "'valor', COALESCE(SUM(precio * stock), 0))::text AS resultado "
            "FROM public.productos;"
        )
        panel.json("POST", f"/sqleditor/query_tool/start/{transaccion}", {
            "sql": consulta, "explain_plan": None,
        })
        limite = time.monotonic() + 30
        while True:
            resultado = panel.json("GET", f"/sqleditor/poll/{transaccion}")
            if resultado.get("status") != "Busy":
                break
            if time.monotonic() >= limite:
                raise RuntimeError("La consulta de pgAdmin excedio 30 segundos.")
            time.sleep(0.25)
        filas = resultado.get("result")
        if resultado.get("status") != "Success" or not isinstance(filas, list) or len(filas) != 1:
            raise RuntimeError("Query Tool no devolvio una fila de resultados correcta.")
        resumen = json.loads(filas[0][0])
        if resumen.get("base") != variables["POSTGRES_DB"] or resumen.get("usuario") != variables["POSTGRES_USER"]:
            raise RuntimeError("La consulta se ejecuto con una base o usuario inesperado.")
        if not isinstance(resumen.get("productos"), int) or resumen["productos"] < 0:
            raise RuntimeError("El conteo de productos no es valido.")
        registrar("[OK] Query Tool de pgAdmin ejecuto SELECT sobre public.productos.")
        registrar("SQL ejecutado: " + consulta)
        registrar("Resultado: " + json.dumps(resumen, ensure_ascii=False, sort_keys=True))
        registrar("La consulta fue enviada por HTTP al panel; PostgreSQL fue consultado por pgAdmin.")
    finally:
        if transaccion is not None:
            panel.json("DELETE", f"/sqleditor/close/{transaccion}")
        panel.json("DELETE", ruta_conexion)
    registrar("[OK] Se cerraron las conexiones de prueba; no se modificaron productos ni se guardaron claves.")


def main():
    lineas = [
        "Verificacion real de pgAdmin y PostgreSQL en Docker Compose",
        "Fecha: " + datetime.now(timezone(timedelta(hours=-5))).isoformat(timespec="seconds"),
        "Zona horaria: America/Guayaquil",
        "Comando: python pruebas/verificar_pgadmin.py",
        "",
    ]
    def registrar(texto):
        lineas.append(texto)
        print(texto)
    codigo = 0
    try:
        verificar(registrar)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        # Los errores generados arriba son mensajes controlados sin respuestas HTTP.
        detalle = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        registrar("[ERROR] " + detalle)
        codigo = 1
    EVIDENCIA.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCIA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
