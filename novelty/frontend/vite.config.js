import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `npm run dev` serves the frontend on :5173 and passes /api to the backend on :8000.
// `npm run build` writes dist/, which the backend serves itself.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
});
