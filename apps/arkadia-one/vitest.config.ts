import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { canonicalAliases } from "./vite.config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: canonicalAliases,
    dedupe: ["react", "react-dom", "firebase"],
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    testTimeout: 20000,
  },
});
