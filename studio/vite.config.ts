import path from "node:path";
import { defineConfig } from "vite";
import { filmProjectPlugin } from "./server/filmPlugin";

const fallbackExampleDir = path.resolve(__dirname, "../examples/lvyinv-90s");

export default defineConfig({
  plugins: [filmProjectPlugin(fallbackExampleDir)],
  server: {
    host: "127.0.0.1",
    port: 5179,
    strictPort: false,
  },
  preview: {
    host: "127.0.0.1",
    port: 4179,
    strictPort: false,
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
});
