import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Forward /api/... to FastAPI without the /api prefix. The browser sees one
// origin, so the backend does not need CORS configuration.
const proxy = {
  "/api": {
    target: "http://127.0.0.1:8000",
    changeOrigin: true,
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, proxy },
  preview: { host: "127.0.0.1", port: 4173, proxy },
});
