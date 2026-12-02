import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

import { apiProxy, readServerPort } from "./devProxy.ts";

export default defineConfig(({ command }) => ({
  plugins: [
    // 画面の定義（src/routes）から routeTree.gen.ts を作る。React の変換より前に置く。
    // テストでは作らない（dev と build で作ったものを使う）。
    // 画面ごとにファイルを分けない（qata-server が止まった後も画面を移れるように。docs/adr/0002）
    !process.env.VITEST && tanstackRouter({ target: "react" }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server:
    command === "serve" && !process.env.VITEST
      ? {
          // ほかのオリジンのページに、開発サーバーを呼ばせない
          cors: false,
          proxy: {
            "/api": apiProxy(readServerPort(process.env.QATA_SERVER_PORT)),
          },
        }
      : {},
  // preview は E2E が画面のファイルを出すのに使う。中継しない
  preview: { proxy: {} },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}", "tests/**/*.test.{ts,tsx}"],
    setupFiles: ["./tests/setup.ts"],
  },
}));
