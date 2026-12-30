import { useEffect, useState } from "react";

import { cambiarJugador, obtenerJugadores } from "../api.js";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { BOTON, Cabecera, CAMPO, TarjetaTabla, Td, Th, Titulo } from "../componentes/ui.jsx";
import { POSICIONES } from "../formato.js";

function FilaJugador({ jugador, alGuardar }) {
  const [borrador, setBorrador] = useState(jugador);
  const [estado, setEstado] = useState(null); // null · "guardando" · "guardado" · mensaje de error

  const cambiado =
    borrador.alias !== jugador.alias ||
    (borrador.dorsal ?? null) !== (jugador.dorsal ?? null) ||
    (borrador.posicion ?? "") !== (jugador.posicion ?? "") ||
    borrador.activo !== jugador.activo;

  async function guardar() {
    setEstado("guardando");
    try {
      const actualizado = await cambiarJugador(jugador.id, {
        alias: borrador.alias.trim(),
        dorsal: borrador.dorsal === "" || borrador.dorsal === null ? null : Number(borrador.dorsal),
        posicion: borrador.posicion || null,
        activo: borrador.activo,
      });
      alGuardar(actualizado);
      setBorrador(actualizado);
      setEstado("guardado");
    } catch (e) {
      setEstado(e.message);
    }
  }

  const poner = (campo) => (e) =>
    setBorrador({ ...borrador, [campo]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <tr className={`transition-colors hover:bg-zinc-800/40 ${jugador.activo ? "" : "opacity-50"}`}>
      <Td>
        <input className={`${CAMPO} w-full min-w-24`} aria-label="Alias" value={borrador.alias} onChange={poner("alias")} />
      </Td>
      <Td className="hidden text-zinc-400 sm:table-cell">{jugador.nombre_catapult}</Td>
      <Td>
        <input
          className={`${CAMPO} w-20`}
          aria-label="Dorsal"
          type="number"
          min="1"
          max="99"
          value={borrador.dorsal ?? ""}
          onChange={poner("dorsal")}
        />
      </Td>
      <Td>
        <select
          className={`${CAMPO} w-24`}
          aria-label="Posición"
          value={borrador.posicion ?? ""}
          onChange={poner("posicion")}
        >
          {POSICIONES.map((p) => (
            <option key={p} value={p}>
              {p || "—"}
            </option>
          ))}
        </select>
      </Td>
      <Td>
        <label className="inline-flex cursor-pointer items-center gap-2 text-zinc-300">
          <input type="checkbox" className="accent-emerald-400" checked={borrador.activo} onChange={poner("activo")} />
          {borrador.activo ? "Sí" : "No"}
        </label>
      </Td>
      <Td derecha className="min-w-28">
        {cambiado ? (
          <button className={`${BOTON} !px-3 !py-1.5 !text-xs`} onClick={guardar} disabled={estado === "guardando"}>
            {estado === "guardando" ? "…" : "Guardar"}
          </button>
        ) : estado === "guardado" ? (
          <span className="text-xs text-emerald-400">Guardado</span>
        ) : null}
        {estado && !["guardando", "guardado"].includes(estado) && (
          <p className="mt-1 text-xs text-red-300">{estado}</p>
        )}
      </Td>
    </tr>
  );
}

export default function Jugadores() {
  const [jugadores, setJugadores] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    obtenerJugadores().then(setJugadores).catch((e) => setError(e.message));
  }, []);

  if (error) return <Error mensaje={error} />;
  if (!jugadores) return <Cargando />;
  if (!jugadores.length) {
    return (
      <Vacio>
        Los jugadores se crean solos al <a href="#/importar">importar los CTR</a>.
      </Vacio>
    );
  }

  const reemplazar = (actualizado) =>
    setJugadores((lista) => lista.map((j) => (j.id === actualizado.id ? actualizado : j)));

  return (
    <section className="space-y-6">
      <Titulo subtitulo="El alias es el nombre que sale en todo el panel. Los jugadores dados de baja no aparecen en el semáforo.">
        Jugadores
      </Titulo>
      <TarjetaTabla>
        <Cabecera>
          <Th>Alias</Th>
          <Th className="hidden sm:table-cell">Nombre en Catapult</Th>
          <Th>Dorsal</Th>
          <Th>Posición</Th>
          <Th>Activo</Th>
          <Th />
        </Cabecera>
        <tbody className="divide-y divide-zinc-800/70">
          {jugadores.map((j) => (
            <FilaJugador key={j.id} jugador={j} alGuardar={reemplazar} />
          ))}
        </tbody>
      </TarjetaTabla>
    </section>
  );
}
