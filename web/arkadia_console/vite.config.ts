import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "/",
  css: {
    postcss: "./postcss.config.cjs",
  },
  build: {
    outDir: "dist",
    chunkSizeWarningLimit: 1500,
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-react": ["react", "react-dom"],
          "vendor-firebase": ["firebase/app", "firebase/auth"],
        },
      },
    },
  },
  server: {
    host: true,
    port: 5100,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        secure: false,
      },
      // The SolSpire control plane is mounted at `/solspire`, not under `/api`.
      // Unproxied, a dev server answers `/solspire/projects` with the SPA
      // fallback: the console then parses HTML as JSON and renders its "could not
      // render" boundary, so the browser gates exercised a path no real origin
      // serves. Production is unaffected — FastAPI serves the SPA and the API
      // from one origin.
      "/solspire": {
        target: "http://localhost:8000",
        changeOrigin: true,
        secure: false,
      },
    },
  },
});
