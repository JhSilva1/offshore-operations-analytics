/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The frontend always calls the API on its own origin (/api/...).
// - `npm run dev`: Vite forwards /api to the backend below (no CORS needed).
// - Docker: nginx forwards /api to the backend container (see nginx.conf).
const apiTarget = process.env.VITE_API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
    // Above the 5 s that findBy/waitFor may wait (tests/setup.ts), so a slow first run on a cold
    // cache fails with the real message instead of a bare timeout.
    testTimeout: 15_000,
  },
});
