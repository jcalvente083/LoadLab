import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";

import { borrarSesion, obtenerSesiones } from "../api.js";
import { CajaError, Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { BOTON_SECUNDARIO, Cabecera, TarjetaTabla, Td, Th, Titulo } from "../componentes/ui.jsx";
import { fechaCorta, fechaLarga } from "../formato.js";

export default function Sesiones() {
  const [sesiones, setSesiones] = useState(null);
  const [error, setError] = useState(null);
  const [borrando, setBorrando] = useState(null); // id de la sesión que se está borrando
  const [errorBorrar, setErrorBorrar] = useState(null);

  useEffect(() => {
    obtenerSesiones().then(setSesiones).catch((e) => setError(e.message));
  }, []);

  async function borrar(sesion) {
    const pregunta =
      `¿Borrar la sesión del ${fechaLarga(sesion.fecha)} (${sesion.hora}) y los datos de sus ` +
      `${sesion.jugadores} jugadores? Para recuperarla habrá que volver a importar su CTR.`;
    if (!window.confirm(pregunta)) return;
    setBorrando(sesion.id);
    setErrorBorrar(null);
    try {
      await borrarSesion(sesion.id);
      setSesiones((lista) => lista.filter((s) => s.id !== sesion.id));
    } catch (e) {
      setErrorBorrar(e.message);
    } finally {
      setBorrando(null);
    }
  }

  if (error) return <Error mensaje={error} />;
  if (!sesiones) return <Cargando />;
  if (!sesiones.length) {
    return (
      <Vacio>
        No hay sesiones. <a href="#/importar">Importa los CTR de Catapult</a>.
      </Vacio>
    );
  }

  return (
    <section className="space-y-6">
      <Titulo subtitulo={`${sesiones.length} sesiones importadas, de la más reciente a la más antigua.`}>Sesiones</Titulo>
      {errorBorrar && <CajaError>No se ha podido borrar: {errorBorrar}</CajaError>}
      <TarjetaTabla>
        <Cabecera>
          <Th>Día</Th>
          <Th>Hora</Th>
          <Th>MD</Th>
          <Th>Tipo</Th>
          <Th derecha>Jugadores</Th>
          <Th />
        </Cabecera>
        <tbody className="divide-y divide-zinc-800/70">
          {sesiones.map((s) => (
            <tr key={s.id} className="transition-colors hover:bg-zinc-800/40">
              <Td className="font-medium text-zinc-100">{fechaCorta(s.fecha)}</Td>
              <Td className="tabular-nums text-zinc-400">{s.hora}</Td>
              <Td className="text-zinc-400">{s.md ?? "—"}</Td>
              <Td>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
                    s.tipo === "partido"
                      ? "bg-blue-500/10 text-blue-400 ring-blue-500/30"
                      : "bg-zinc-500/10 text-zinc-400 ring-zinc-500/30"
                  }`}
                >
                  {s.tipo}
                </span>
              </Td>
              <Td derecha>{s.jugadores}</Td>
              <Td derecha>
                <button className={BOTON_SECUNDARIO} onClick={() => borrar(s)} disabled={borrando !== null}>
                  <Trash2 className="h-3.5 w-3.5" />
                  {borrando === s.id ? "…" : "Borrar"}
                </button>
              </Td>
            </tr>
          ))}
        </tbody>
      </TarjetaTabla>
    </section>
  );
}
