import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { readSgBasemap } from "./local-sg-basemap.mjs";

export default defineConfig({
  base: "./",
  plugins: [react()],
  define: { __SG_BASEMAP_POLYGONS__: JSON.stringify(readSgBasemap()) },
  server: { host: "127.0.0.1", port: 1420, strictPort: true },
});
