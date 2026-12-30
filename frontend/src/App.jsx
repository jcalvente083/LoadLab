import { useEffect, useState } from "react";
import { Activity, CalendarDays, Download, FileUp, Users } from "lucide-react";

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
  { ruta: "hoy", texto: "Hoy", icono: Activity },
  { ruta: "jugadores", texto: "Jugadores", icono: Users },
  { ruta: "sesiones", texto: "Sesiones", icono: CalendarDays },
  { ruta: "importar", texto: "Importar", icono: FileUp },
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
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-zinc-800 bg-zinc-950/80 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4 sm:gap-6 sm:px-6">
          <a href="#/hoy" className="shrink-0">
            <img src="/icono.png" alt="LoadLab" width="90" height="44" />
          </a>
          <nav className="flex gap-1">
            {MENU.map(({ ruta: destino, texto, icono: Icono }) => (
              <a
                key={destino}
                href={`#/${destino}`}
                title={texto}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors sm:px-3 ${
                  activa === destino ? "bg-zinc-800 text-zinc-100" : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Icono className="h-4 w-4" />
                <span className="sr-only md:not-sr-only">{texto}</span>
              </a>
            ))}
          </nav>
          <a
            href={urlExcel()}
            download
            title="Descargar Excel"
            className="ml-auto inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-200"
          >
            <Download className="h-4 w-4" />
            <span className="sr-only md:not-sr-only">Descargar Excel</span>
          </a>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">{contenido}</main>

      <footer className="mx-auto max-w-7xl px-4 pb-10 text-xs text-zinc-600 sm:px-6">
        LoadLab · Carga y alertas del cuerpo técnico
      </footer>
    </div>
  );
}
