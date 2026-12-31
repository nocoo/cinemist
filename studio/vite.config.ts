import path from "node:path";
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite";
import { filmProjectPlugin } from "./server/filmPlugin";

const fallbackExampleDir = path.resolve(__dirname, "../examples");

export default defineConfig(({ command, mode }) => {
  const useLocalLibrary =
    command === "serve" && mode === "development" && process.env.CF_DEV !== "1";

  const plugins = useLocalLibrary
    ? [filmProjectPlugin(fallbackExampleDir)]
    : [
        cloudflare(
          mode === "test"
            ? {
                remoteBindings: false,
                ...(process.env.CF_PERSIST_PATH
                  ? { persistState: { path: process.env.CF_PERSIST_PATH } }
                  : {}),
              }
            : undefined,
        ),
      ];

  return {
    plugins,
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
  };
});
