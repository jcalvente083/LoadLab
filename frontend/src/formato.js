// Formatos para mostrar los datos «a la española»: 1,37 · 4.550 m · dom 13 dic

const numero = (decimales) =>
  new Intl.NumberFormat("es-ES", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });

export function num(valor, decimales = 2) {
  if (valor === null || valor === undefined) return "—";
  return numero(decimales).format(valor);
}

export function fechaCorta(iso) {
  if (!iso) return "—";
  // «2026-12-13» → fecha local (sin la hora, para que no cambie de día por la zona horaria)
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-ES", { weekday: "short", day: "numeric", month: "short" });
}

export function fechaLarga(iso) {
  if (!iso) return "—";
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-ES", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

// Nombre y estilos de cada zona del semáforo
export const ZONAS = {
  rojo: {
    nombre: "Rojo",
    color: "#f87171",
    texto: "text-red-400",
    fondo: "bg-red-500/10",
    anillo: "ring-red-500/30",
    barra: "bg-red-400",
  },
  ambar: {
    nombre: "Ámbar",
    color: "#fbbf24",
    texto: "text-amber-400",
    fondo: "bg-amber-500/10",
    anillo: "ring-amber-500/30",
    barra: "bg-amber-400",
  },
  verde: {
    nombre: "Verde",
    color: "#34d399",
    texto: "text-emerald-400",
    fondo: "bg-emerald-500/10",
    anillo: "ring-emerald-500/30",
    barra: "bg-emerald-400",
  },
  sin_datos: {
    nombre: "Sin datos",
    color: "#a1a1aa",
    texto: "text-zinc-400",
    fondo: "bg-zinc-500/10",
    anillo: "ring-zinc-500/30",
    barra: "bg-zinc-400",
  },
};

export const zonaDe = (zona) => ZONAS[zona] ?? ZONAS.sin_datos;

// Mismos umbrales que config/calculos.yaml (zonas). Si se cambian allí, cambiarlos aquí.
// (Más adelante, la API podría devolverlos para no tenerlos en dos sitios.)
export const UMBRALES_ACWR = { bajo: 0.8, alto: 1.3, muyAlto: 1.5 };

export const POSICIONES = ["", "POR", "LAT", "CEN", "MED", "EXT", "DEL"];
