import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run dev` proxies data to a local `faultline serve`.
export default defineConfig({
  base: "./",
  plugins: [react()],
  server: { proxy: { "/data": "http://127.0.0.1:8000" } },
  preview: { proxy: {} }, // preview serves the committed demo data in dist/data
});
