"use strict";

const obtener = id => document.getElementById(id);
const api = "/api/productos";
const dinero = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const ventana = obtener("ventana");
const formulario = obtener("formulario");
const buscar = obtener("buscar");
const filtro = obtener("filtro");
let productos = [];
let accion;
let seleccionado;
let temporizador;

async function solicitar(ruta, opciones = {}) {
  let respuesta;
  try {
    respuesta = await fetch(ruta, {
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
      ...opciones
    });
  } catch {
    throw new Error("No se recibió respuesta del servidor. Actualiza el inventario para comprobar el estado.");
  }
  if (!respuesta.ok) {
    const { detail } = await respuesta.json().catch(() => ({}));
    if (typeof detail === "string") throw new Error(detail);
    if (respuesta.status === 422) throw new Error("Revisa el nombre, el precio y el stock del producto.");
    throw new Error("El servidor devolvió el código " + respuesta.status + ". Inténtalo de nuevo.");
  }
  return respuesta.status === 204 || ruta === "/salud" ? null : respuesta.json();
}

function normalizar(texto) {
  return texto.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

function iconoDe(nombre) {
  const texto = normalizar(nombre);
  if (texto.includes("teclado")) return "teclado";
  if (/mouse|raton/.test(texto)) return "mouse";
  if (/monitor|pantalla/.test(texto)) return "monitor";
  if (texto.includes("usb")) return "usb";
  return "caja";
}

function crearFila(producto) {
  const { id, nombre, precio, stock } = producto;
  const fila = obtener("fila").content.firstElementChild.cloneNode(true);
  const celdas = fila.cells;
  celdas[0].textContent = id;
  fila.querySelector(".producto use").setAttribute("href", "#" + iconoDe(nombre));
  fila.querySelector(".producto span").textContent = nombre;
  celdas[2].textContent = dinero.format(precio);
  const cantidad = celdas[3].firstElementChild;
  cantidad.textContent = stock === 0 ? "Agotado" : stock;
  cantidad.classList.toggle("agotado", stock === 0);
  celdas[4].textContent = dinero.format(precio * stock);
  for (const tipo of ["editar", "eliminar"]) {
    const boton = fila.querySelector("." + tipo);
    boton.setAttribute("aria-label", boton.title + " " + nombre);
    boton.onclick = () => abrir(tipo, producto);
  }
  return fila;
}

function mostrarFilas() {
  const texto = normalizar(buscar.value.trim());
  const visibles = productos.filter(({ id, nombre, stock }) => {
    const coincide = normalizar(nombre).includes(texto) || String(id) === texto;
    const disponible = stock > 0 ? "disponibles" : "agotados";
    return coincide && (filtro.value === "todos" || filtro.value === disponible);
  });
  obtener("filas").replaceChildren(...visibles.map(crearFila));
  obtener("vacio").hidden = visibles.length > 0;
  obtener("vacio").textContent = productos.length
    ? "No hay productos que coincidan con la búsqueda y el filtro."
    : "El inventario está vacío. Usa «Nuevo producto» para empezar.";
  obtener("cantidad").textContent = "Mostrando " + visibles.length + " de " + productos.length
    + (productos.length === 1 ? " producto" : " productos");
}

// El resumen siempre corresponde al inventario completo, incluso al filtrar.
function actualizarResumen() {
  obtener("total").textContent = productos.length;
  obtener("unidades").textContent = productos.reduce((suma, p) => suma + p.stock, 0);
  const centavos = productos.reduce((suma, p) => suma + Math.round(p.precio * 100) * p.stock, 0);
  const valor = obtener("valor");
  valor.textContent = dinero.format(centavos / 100);
  valor.classList.toggle("largo", valor.textContent.length > 12);
}

async function cargar() {
  const estado = obtener("estado");
  const error = obtener("error");
  obtener("nuevo").disabled = obtener("actualizar").disabled = true;
  obtener("filas").inert = true;
  estado.className = "";
  estado.textContent = "Conectando…";
  try {
    await solicitar("/salud");
    productos = await solicitar(api);
    error.hidden = true;
    actualizarResumen();
    mostrarFilas();
    estado.className = "conectado";
    estado.textContent = "En línea";
    obtener("nuevo").disabled = false;
  } catch (excepcion) {
    estado.className = "fallo";
    estado.textContent = "Sin conexión";
    productos = [];
    error.textContent = "No se pudo actualizar el inventario. " + excepcion.message;
    error.hidden = false;
    obtener("vacio").hidden = true;
    obtener("nuevo").disabled = true;
    obtener("filas").replaceChildren();
    obtener("cantidad").textContent = "";
    for (const id of ["total", "unidades", "valor"]) obtener(id).textContent = "—";
  } finally {
    obtener("filas").inert = false;
    obtener("actualizar").disabled = false;
    buscar.disabled = filtro.disabled = !error.hidden;
  }
}

function abrir(tipo, producto = null) {
  accion = tipo;
  seleccionado = producto;
  const borrar = tipo === "eliminar";
  const titulos = { nuevo: "Nuevo producto", editar: "Editar producto", eliminar: "Eliminar producto" };
  obtener("encabezado").textContent = titulos[tipo];
  obtener("error-formulario").hidden = true;
  obtener("campos").hidden = obtener("campos").disabled = borrar;
  obtener("confirmacion").hidden = !borrar;
  obtener("confirmacion").querySelector("strong").textContent = producto?.nombre ?? "";
  obtener("nombre").value = producto?.nombre ?? "";
  obtener("precio").value = producto ? Number(producto.precio).toFixed(2) : "";
  obtener("stock").value = producto?.stock ?? "";
  obtener("guardar").textContent = borrar ? "Eliminar" : "Guardar";
  obtener("guardar").classList.toggle("peligro", borrar);
  ventana.showModal();
  obtener(borrar ? "cancelar" : "nombre").focus();
}

function avisar(mensaje) {
  clearTimeout(temporizador);
  obtener("aviso").textContent = mensaje;
  temporizador = setTimeout(() => { obtener("aviso").textContent = ""; }, 3200);
}

formulario.onsubmit = async evento => {
  evento.preventDefault();
  const metodos = { nuevo: "POST", editar: "PUT", eliminar: "DELETE" };
  const mensajes = { nuevo: "Producto creado.", editar: "Cambios guardados.", eliminar: "Producto eliminado." };
  const ruta = seleccionado ? api + "/" + seleccionado.id : api;
  const opciones = { method: metodos[accion] };
  if (accion !== "eliminar") {
    opciones.headers = { "Content-Type": "application/json" };
    opciones.body = JSON.stringify({
      nombre: obtener("nombre").value.trim(),
      precio: obtener("precio").valueAsNumber,
      stock: obtener("stock").valueAsNumber
    });
  }
  const error = obtener("error-formulario");
  error.hidden = true;
  const botones = formulario.querySelectorAll("button");
  botones.forEach(b => { b.disabled = true; });
  try {
    await solicitar(ruta, opciones);
    ventana.close();
    if (accion !== "eliminar") {
      buscar.value = "";
      filtro.value = "todos";
    }
    avisar(mensajes[accion]);
    await cargar();
  } catch (excepcion) {
    error.textContent = excepcion.message;
    error.hidden = false;
  } finally {
    botones.forEach(b => { b.disabled = false; });
  }
};

ventana.oncancel = evento => { if (obtener("guardar").disabled) evento.preventDefault(); };
obtener("salir").onclick = obtener("cancelar").onclick = () => ventana.close();
obtener("nuevo").onclick = () => abrir("nuevo");
obtener("actualizar").onclick = cargar;
buscar.oninput = mostrarFilas;
filtro.onchange = mostrarFilas;
cargar();
