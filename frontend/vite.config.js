import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// En desarrollo, las peticiones a /api/... se reenvían a la API de FastAPI (uvicorn, puerto 8000).
// Así el frontend y la API parecen el mismo sitio y no hace falta configurar CORS.
//   /api/hoy  →  http://127.0.0.1:8000/hoy
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (ruta) => ruta.replace(/^\/api/, ""),
      },
    },
  },
});
