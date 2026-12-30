// Piezas visuales comunes, con el estilo de AcuteLab.

export const CAMPO =
  "rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-sm text-zinc-200 focus:border-zinc-600 focus:outline-none";

export const BOTON =
  "inline-flex items-center justify-center gap-2 rounded-lg bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-900 transition-colors hover:bg-white disabled:opacity-50";

export const BOTON_SECUNDARIO =
  "inline-flex items-center justify-center gap-1.5 rounded-lg bg-zinc-800/70 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:bg-zinc-700 disabled:opacity-50";

export function Titulo({ children, subtitulo }) {
  return (
    <div>
      <h1 className="text-xl font-semibold text-zinc-100">{children}</h1>
      {subtitulo && <p className="mt-1 text-sm text-zinc-500">{subtitulo}</p>}
    </div>
  );
}

export function Tarjeta({ titulo, subtitulo, accion, children }) {
  return (
    <section className="rounded-xl border border-zinc-800 bg-zinc-900/60">
      {(titulo || accion) && (
        <header className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">{titulo}</h2>
            {subtitulo && <div className="mt-0.5 text-xs text-zinc-500">{subtitulo}</div>}
          </div>
          {accion}
        </header>
      )}
      <div className="px-5 pb-5 pt-4">{children}</div>
    </section>
  );
}

// Tarjeta sin márgenes para una tabla, con una barra opcional encima (p. ej. los filtros)
export function TarjetaTabla({ barra, children }) {
  return (
    <section className="rounded-xl border border-zinc-800 bg-zinc-900/60">
      {barra && <div className="border-b border-zinc-800 p-4">{barra}</div>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">{children}</table>
      </div>
    </section>
  );
}

export function Cabecera({ children }) {
  return (
    <thead className="text-xs uppercase tracking-wide text-zinc-500">
      <tr className="border-b border-zinc-800">{children}</tr>
    </thead>
  );
}

export function Th({ derecha, className = "", children }) {
  return <th className={`px-4 py-3 font-medium ${derecha ? "text-right" : "text-left"} ${className}`}>{children}</th>;
}

export function Td({ derecha, className = "", children }) {
  return <td className={`px-4 py-3 ${derecha ? "text-right tabular-nums" : ""} ${className}`}>{children}</td>;
}

export function Cifra({ icono: Icono, nombre, valor, tono = "text-zinc-100" }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
      <div className="flex items-center gap-2 text-xs text-zinc-500">
        <Icono className="h-3.5 w-3.5" />
        {nombre}
      </div>
      <div className={`mt-2 text-2xl font-semibold tabular-nums ${tono}`}>{valor}</div>
    </div>
  );
}

// opciones: [{ valor, texto, cuantos }]
export function Filtros({ opciones, activo, alElegir }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {opciones.map(({ valor, texto, cuantos }) => (
        <button
          key={valor}
          onClick={() => alElegir(valor)}
          className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
            activo === valor ? "bg-zinc-100 text-zinc-900" : "bg-zinc-800/70 text-zinc-400 hover:text-zinc-200"
          }`}
        >
          {texto} {cuantos !== undefined && <span className="opacity-60">{cuantos}</span>}
        </button>
      ))}
    </div>
  );
}
