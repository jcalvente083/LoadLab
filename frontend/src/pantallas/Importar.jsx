import { useRef, useState } from "react";
import { FileUp, Loader2 } from "lucide-react";

import { importarVarios } from "../api.js";
import { CajaError } from "../componentes/Estado.jsx";
import ResultadoImportacion from "../componentes/ResultadoImportacion.jsx";
import { BOTON, BOTON_SECUNDARIO, Tarjeta, Titulo } from "../componentes/ui.jsx";

export default function Importar() {
  const [archivos, setArchivos] = useState([]);
  const [arrastrando, setArrastrando] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState(null);
  const selector = useRef(null);

  function anadir(lista) {
    const csv = [...lista].filter((a) => a.name.toLowerCase().endsWith(".csv"));
    // Sin repetir el mismo archivo si se arrastra dos veces
    setArchivos((actuales) => {
      const nombres = new Set(actuales.map((a) => a.name));
      return [...actuales, ...csv.filter((a) => !nombres.has(a.name))];
    });
    setResultado(null);
  }

  async function importar() {
    setEnviando(true);
    setError(null);
    try {
      setResultado(await importarVarios(archivos));
      setArchivos([]);
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="space-y-6">
      <Titulo subtitulo="Los CTR que se descargan de Catapult OpenField, uno o muchos a la vez.">Importar sesiones</Titulo>

      <Tarjeta>
        <div
          className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-dashed px-4 py-8 text-center transition-colors ${
            arrastrando ? "border-emerald-400 bg-emerald-500/5" : "border-zinc-700 hover:border-zinc-500"
          }`}
          onDragOver={(e) => {
            e.preventDefault();
            setArrastrando(true);
          }}
          onDragLeave={() => setArrastrando(false)}
          onDrop={(e) => {
            e.preventDefault();
            setArrastrando(false);
            anadir(e.dataTransfer.files);
          }}
          onClick={() => selector.current.click()}
        >
          <FileUp className="h-5 w-5 text-zinc-400" />
          <span className="text-sm text-zinc-300">Arrastra aquí los CSV</span>
          <span className="text-xs text-zinc-500">o haz clic para elegirlos</span>
          <input
            ref={selector}
            type="file"
            accept=".csv"
            multiple
            hidden
            onChange={(e) => {
              anadir(e.target.files);
              e.target.value = "";
            }}
          />
        </div>
      </Tarjeta>

      {archivos.length > 0 && (
        <Tarjeta
          titulo={archivos.length === 1 ? "1 archivo preparado" : `${archivos.length} archivos preparados`}
          accion={
            <div className="flex gap-2">
              <button className={BOTON_SECUNDARIO} onClick={() => setArchivos([])} disabled={enviando}>
                Quitar todos
              </button>
              <button className={BOTON} onClick={importar} disabled={enviando}>
                {enviando && <Loader2 className="h-4 w-4 animate-spin" />}
                {enviando ? "Importando…" : "Importar"}
              </button>
            </div>
          }
        >
          <ul className="max-h-80 divide-y divide-zinc-800/70 overflow-y-auto text-sm text-zinc-200">
            {archivos.map((a) => (
              <li key={a.name} className="py-2">
                {a.name}{" "}
                <span className="text-xs text-zinc-500">{(a.size / 1024).toFixed(1).replace(".", ",")} KB</span>
              </li>
            ))}
          </ul>
        </Tarjeta>
      )}

      {error && <CajaError>{error}</CajaError>}

      {resultado && <ResultadoImportacion resultado={resultado} />}
    </section>
  );
}
