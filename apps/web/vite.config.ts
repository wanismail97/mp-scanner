import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const apiTarget = process.env.MPS_API_URL ?? "http://localhost:8000";

export default defineConfig({
  resolve: { alias: { "~": fileURLToPath(new URL(".", import.meta.url)) } },
  server: {
    port: 3000,
    // In development the backend runs separately; in production Nginx routes /api.
    proxy: {
      "/api": { target: apiTarget, changeOrigin: false },
      "/healthz": { target: apiTarget, changeOrigin: false },
    },
  },
  plugins: [
    tanstackStart({
      srcDirectory: "app",
      router: { routesDirectory: "../routes", generatedRouteTree: "routeTree.gen.ts" },
      // Every route renders in the browser, so the build is a static SPA served by Nginx.
      spa: { enabled: true },
    }),
    viteReact(),
    tailwindcss(),
  ],
});
