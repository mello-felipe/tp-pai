import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Em desenvolvimento, /api vai para o backend (python -m pse.api): mesma origem, sem CORS.
// API_URL é definida no docker-compose (o backend é outro container).
// Declara só o process.env usado aqui, em vez de @types/node: assim os globais do
// Node não vazam para o código de src/ (o tsconfig inclui os dois).
declare const process: { env: Record<string, string | undefined> };
const API_TARGET = process.env.API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: { "/api": { target: API_TARGET, changeOrigin: true } },
  },
});
