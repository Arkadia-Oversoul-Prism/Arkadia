import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

/**
 * The app imports the canonical identity, API and project contracts from
 * `web/arkadia_console/src`. Those files sit outside this package root, so bare
 * imports must be resolved from this app's own dependency tree; the aliases
 * below make that explicit and keep one React/Firebase instance in the bundle.
 */
const appNode = (path: string): string =>
  fileURLToPath(new URL(`./node_modules/${path}`, import.meta.url));

export const canonicalAliases = [
  { find: /^react$/, replacement: appNode("react") },
  { find: /^react\/(.*)$/, replacement: appNode("react/$1") },
  { find: /^react-dom$/, replacement: appNode("react-dom") },
  { find: /^react-dom\/(.*)$/, replacement: appNode("react-dom/$1") },
  { find: /^firebase$/, replacement: appNode("firebase") },
  { find: /^firebase\/(.*)$/, replacement: appNode("firebase/$1") },
];

export default defineConfig({
  plugins: [react()],
  base: "/",
  resolve: {
    alias: canonicalAliases,
    dedupe: ["react", "react-dom", "firebase"],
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
    port: 5200,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        secure: false,
      },
      "/solspire": {
        target: "http://localhost:8000",
        changeOrigin: true,
        secure: false,
      },
    },
  },
});
