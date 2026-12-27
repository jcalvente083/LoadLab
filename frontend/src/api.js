// Todas las llamadas a la API en un solo sitio.
// En desarrollo, «/api» lo reenvía Vite a FastAPI (ver vite.config.js).

const BASE = import.meta.env.VITE_API ?? "/api";

async function pedir(ruta, opciones = {}) {
  const respuesta = await fetch(`${BASE}${ruta}`, opciones);
  if (!respuesta.ok) {
    // FastAPI devuelve los errores como {"detail": "..."} (o una lista, en los 422 de validación)
    let mensaje = `Error ${respuesta.status}`;
    try {
      const cuerpo = await respuesta.json();
      if (typeof cuerpo.detail === "string") mensaje = cuerpo.detail;
      else if (Array.isArray(cuerpo.detail)) mensaje = cuerpo.detail.map((e) => e.msg).join(" · ");
    } catch {
      // la respuesta no era JSON: se queda el mensaje genérico
    }
    throw new Error(mensaje);
  }
  if (respuesta.status === 204) return null; // sin contenido (p. ej. al borrar)
  return respuesta.json();
}

export const obtenerHoy = () => pedir("/hoy");

export const obtenerSesiones = () => pedir("/sesiones");

export const borrarSesion = (sesionId) => pedir(`/sesiones/${sesionId}`, { method: "DELETE" });

export const obtenerJugadores = () => pedir("/jugadores");

export const obtenerEvolucion = (jugadorId, dias) =>
  pedir(`/jugadores/${jugadorId}/evolucion?dias=${dias}`);

export const cambiarJugador = (jugadorId, cambios) =>
  pedir(`/jugadores/${jugadorId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cambios),
  });

export function importarVarios(archivos) {
  const formulario = new FormData();
  for (const archivo of archivos) formulario.append("archivos", archivo);
  return pedir("/importar/varios", { method: "POST", body: formulario });
}

export function urlExcel({ desde, hasta } = {}) {
  const parametros = new URLSearchParams();
  if (desde) parametros.set("desde", desde);
  if (hasta) parametros.set("hasta", hasta);
  const consulta = parametros.toString();
  return `${BASE}/export.xlsx${consulta ? `?${consulta}` : ""}`;
}
