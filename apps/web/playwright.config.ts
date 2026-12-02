import { defineConfig, devices } from "@playwright/test";

// qata-server が配るのと同じ、ビルドした画面のファイルを出して確かめる。/api/ はテストの中でモックする。
// 使っているポートがあれば QATA_WEB_E2E_PORT で変える
const port = process.env.QATA_WEB_E2E_PORT ?? "4180";
const baseUrl = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: baseUrl },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: `npm run build && npx vite preview --host 127.0.0.1 --port ${port} --strictPort`,
    url: baseUrl,
    // ほかの作業のサーバーを、画面のファイルのサーバーと取り違えない
    reuseExistingServer: false,
  },
});
