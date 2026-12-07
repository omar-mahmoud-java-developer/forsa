import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The build goes into the Python package so `forsa serve` (and pip installs) ship the dashboard.
export default defineConfig({
  plugins: [react()],
  base: "/",
  build: { outDir: "../src/forsa/web", emptyOutDir: true, sourcemap: false },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
