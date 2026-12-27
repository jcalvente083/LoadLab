// Cada alerta lleva su origen: «regla» (umbrales del cuerpo técnico) o «modelo» (predicción, experimental).

export default function Alertas({ alertas }) {
  if (!alertas?.length) return null;
  return (
    <ul className="alertas">
      {alertas.map((alerta, i) => (
        <li key={i} className={`alerta alerta-${alerta.nivel}`}>
          <span className={`origen origen-${alerta.origen}`}>
            {alerta.origen === "modelo" ? "Modelo · experimental" : "Regla"}
          </span>
          {alerta.texto.replace(/(\d)\.(\d)/g, "$1,$2")}
        </li>
      ))}
    </ul>
  );
}
