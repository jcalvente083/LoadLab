import { num, zonaDe } from "../formato.js";

export function EtiquetaZona({ zona }) {
  const z = zonaDe(zona);
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${z.fondo} ${z.texto} ${z.anillo}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${z.barra}`} />
      {z.nombre}
    </span>
  );
}

// Anillo con el agudo:crónico en el centro. El anillo se completa en 2.
export function AnilloAcwr({ acwr, zona }) {
  const z = zonaDe(zona);
  const radio = 44;
  const vuelta = 2 * Math.PI * radio;
  const parte = Math.max(0, Math.min(1, (acwr ?? 0) / 2));
  return (
    <div className="relative h-[120px] w-[120px] shrink-0">
      <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx="50" cy="50" r={radio} fill="none" stroke="#27272a" strokeWidth="8" />
        {parte > 0 && (
          <circle
            cx="50"
            cy="50"
            r={radio}
            fill="none"
            stroke={z.color}
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={`${parte * vuelta} ${vuelta}`}
            style={{ transition: "stroke-dasharray .5s ease" }}
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={`text-2xl font-semibold tabular-nums ${z.texto}`}>{num(acwr)}</span>
        <span className="text-[10px] tracking-wide text-zinc-500">agudo:crónico</span>
      </div>
    </div>
  );
}
