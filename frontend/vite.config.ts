import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Em desenvolvimento, /api vai para o backend (python -m pse.api): mesma origem, sem CORS.
// API_URL é definida no docker-compose (o backend é outro container).
const API_TARGET = process.env.API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: { "/api": { target: API_TARGET, changeOrigin: true } },
  },
});
