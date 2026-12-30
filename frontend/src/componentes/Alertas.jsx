// Cada alerta lleva su origen: «regla» (umbrales del cuerpo técnico) o «modelo» (predicción, experimental).

export default function Alertas({ alertas, className = "" }) {
  if (!alertas?.length) return null;
  return (
    <ul className={`space-y-1 text-xs ${className}`}>
      {alertas.map((alerta, i) => (
        <li key={i} className={alerta.nivel === "alta" ? "text-red-300" : "text-amber-300"}>
          <span
            className={`mr-1.5 inline-block rounded px-1.5 text-[10px] uppercase leading-4 tracking-wide ring-1 ring-inset ${
              alerta.origen === "modelo" ? "text-blue-400 ring-blue-500/40" : "text-zinc-400 ring-zinc-700"
            }`}
          >
            {alerta.origen === "modelo" ? "Modelo · experimental" : "Regla"}
          </span>
          {alerta.texto.replace(/(\d)\.(\d)/g, "$1,$2")}
        </li>
      ))}
    </ul>
  );
}
