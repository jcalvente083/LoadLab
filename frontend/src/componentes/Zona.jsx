import { ZONAS } from "../formato.js";

export function PuntoZona({ zona }) {
  return <span className="punto" style={{ background: ZONAS[zona]?.color }} title={ZONAS[zona]?.nombre} />;
}

export function EtiquetaZona({ zona }) {
  return (
    <span className="etiqueta-zona" style={{ "--color": ZONAS[zona]?.color }}>
      <PuntoZona zona={zona} />
      {ZONAS[zona]?.nombre}
    </span>
  );
}
