import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // pin IPv4: Node sends `localhost` to ::1, where a foreign Docker
      // service also listens on 8000 and 404s our /api/auth routes.
      "/api": "http://127.0.0.1:8000",
      "/analysis": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
      "/jobs": "http://127.0.0.1:8000",
      "/mcp": "http://127.0.0.1:8000",
      "/resumes": "http://127.0.0.1:8000",
      "/worker": "http://127.0.0.1:8000",
    },
  },
});
