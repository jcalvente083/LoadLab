import { useRef, useState } from "react";

import { importarVarios } from "../api.js";
import ResultadoImportacion from "../componentes/ResultadoImportacion.jsx";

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
    <section>
      <div className="titulo">
        <div>
          <h1>Importar sesiones</h1>
          <p className="subtitulo">Los CTR que se descargan de Catapult OpenField, uno o muchos a la vez.</p>
        </div>
      </div>

      <div
        className={`zona-arrastre ${arrastrando ? "arrastrando" : ""}`}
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
        <strong>Arrastra aquí los CSV</strong>
        <span>o haz clic para elegirlos</span>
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

      {archivos.length > 0 && (
        <div className="panel">
          <div className="titulo-panel">
            <h2>{archivos.length === 1 ? "1 archivo" : `${archivos.length} archivos`} preparados</h2>
            <div className="acciones">
              <button className="boton boton-secundario" onClick={() => setArchivos([])} disabled={enviando}>
                Quitar todos
              </button>
              <button className="boton" onClick={importar} disabled={enviando}>
                {enviando ? "Importando…" : "Importar"}
              </button>
            </div>
          </div>
          <ul className="lista-archivos">
            {archivos.map((a) => (
              <li key={a.name}>
                {a.name} <small>{(a.size / 1024).toFixed(1).replace(".", ",")} KB</small>
              </li>
            ))}
          </ul>
        </div>
      )}

      {error && <div className="estado estado-error">{error}</div>}

      {resultado && <ResultadoImportacion resultado={resultado} />}
    </section>
  );
}
