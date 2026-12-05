import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    // 画面の定義（src/routes）から routeTree.gen.ts を作る。React の変換より前に置く。
    // テストでは作らない（dev と build で作ったものを使う）
    !process.env.VITEST && tanstackRouter({ target: "react" }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  // ほかのオリジンのページに、開発サーバーを呼ばせない
  server: { cors: false },
  // preview は E2E が画面のファイルを出すのに使う
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}", "tests/**/*.test.{ts,tsx}"],
  },
});
