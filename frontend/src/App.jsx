import { useEffect, useState } from "react";

import { urlExcel } from "./api.js";
import Hoy from "./pantallas/Hoy.jsx";
import Importar from "./pantallas/Importar.jsx";
import Jugador from "./pantallas/Jugador.jsx";
import Jugadores from "./pantallas/Jugadores.jsx";
import Sesiones from "./pantallas/Sesiones.jsx";

// Navegación con la parte «#» de la URL: #/hoy, #/jugador/17, #/importar…
// Así funcionan el botón «atrás» del navegador y los enlaces directos, sin librerías extra.
function leerRuta() {
  const [pantalla = "hoy", id] = window.location.hash.replace(/^#\/?/, "").split("/");
  return { pantalla, id: id ? Number(id) : null };
}

export function ir(ruta) {
  window.location.hash = `#/${ruta}`;
}

const MENU = [
  { ruta: "hoy", texto: "Hoy" },
  { ruta: "jugadores", texto: "Jugadores" },
  { ruta: "sesiones", texto: "Sesiones" },
  { ruta: "importar", texto: "Importar" },
];

export default function App() {
  const [ruta, setRuta] = useState(leerRuta());

  useEffect(() => {
    const alCambiar = () => setRuta(leerRuta());
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  let contenido;
  if (ruta.pantalla === "jugador" && ruta.id) contenido = <Jugador jugadorId={ruta.id} />;
  else if (ruta.pantalla === "jugadores") contenido = <Jugadores />;
  else if (ruta.pantalla === "sesiones") contenido = <Sesiones />;
  else if (ruta.pantalla === "importar") contenido = <Importar />;
  else contenido = <Hoy />;

  const activa = ruta.pantalla === "jugador" ? "hoy" : ruta.pantalla;

  return (
    <div className="app">
      <header className="cabecera">
        <a className="marca" href="#/hoy">
          <img src="/icono.png" alt="LoadLab" width="100" height="49" />
          <span>
            <small>Carga y alertas del cuerpo técnico</small>
          </span>
        </a>
        <nav className="menu">
          {MENU.map((opcion) => (
            <a key={opcion.ruta} href={`#/${opcion.ruta}`} className={activa === opcion.ruta ? "activa" : ""}>
              {opcion.texto}
            </a>
          ))}
          <a className="boton boton-secundario" href={urlExcel()} download>
            Descargar Excel
          </a>
        </nav>
      </header>
      <main className="contenido">{contenido}</main>
    </div>
  );
}
