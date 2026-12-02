// ブラウザの /api/ へのリクエストを、契約の形の応答に置き換える（qata-server は立てない）
import type { Page, Route } from "@playwright/test";

export const NAMES = ["C", "W", "メモ帳 #1 ?50%"];

const procedures: Record<string, object> = {
  C: {
    operations: [
      {
        operation: "call_procedure",
        arguments: { name: "W", values: { ms: 1000 } },
      },
    ],
  },
  W: {
    parameters: [{ name: "ms", type: "integer", description: "待つ時間" }],
    operations: [
      { operation: "wait", arguments: { milliseconds: { parameter: "ms" } } },
    ],
  },
  "メモ帳 #1 ?50%": {
    operations: [{ operation: "wait", arguments: { milliseconds: 1000 } }],
  },
};

type RunHandler = (route: Route) => Promise<void>;

export async function mockApi(page: Page, run?: RunHandler): Promise<void> {
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    if (request.method() === "POST" && run !== undefined) {
      await run(route);
      return;
    }
    const path = new URL(request.url()).pathname;
    if (path === "/api/procedures") {
      await route.fulfill({
        json: {
          procedures: NAMES.map((name) => ({
            name,
            description: `${name} の説明`,
            operation_count: 1,
          })),
        },
      });
      return;
    }
    const name = decodeURIComponent(path.slice("/api/procedures/".length));
    const found = procedures[name];
    if (found === undefined) {
      await route.fulfill({
        status: 404,
        contentType: "application/problem+json",
        body: JSON.stringify({
          type: "about:blank",
          title: "ありません",
          status: 404,
          code: "procedure_not_found",
        }),
      });
      return;
    }
    await route.fulfill({ json: { name, ...found } });
  });
}
