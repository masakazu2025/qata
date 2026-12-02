// 一覧と中身の流れ（docs/design/app-shell.md・procedure-list.md・procedure-detail.md）
import { expect, test } from "@playwright/test";

import { mockApi, NAMES } from "./mockApi";

const NOTEPAD = "メモ帳 #1 ?50%";

test("APP-ORIGIN-02 APP-SEQ-01 リクエストは、画面を配ったオリジンにだけ送る", async ({
  page,
  baseURL,
}) => {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  await mockApi(page);

  await page.goto("/");
  await page.getByRole("link", { name: "W", exact: true }).click();
  await expect(page.getByRole("list", { name: "操作" })).toBeVisible();

  const outside = urls.filter(
    (url) => !url.startsWith("data:") && new URL(url).origin !== baseURL,
  );
  expect(outside).toEqual([]);
  expect(urls).toContain(`${String(baseURL)}/api/procedures/W`);
});

test("APP-URL-01 LIST-VIEW-02 入口は、返った順の一覧", async ({ page }) => {
  await mockApi(page);

  await page.goto("/");

  await expect(
    page.getByRole("list", { name: "手順" }).getByRole("link"),
  ).toHaveText(NAMES);
});

test("APP-URL-02 APP-URL-03 記号と日本語の名前を開き、読み直し・貼り直しで同じ中身", async ({
  page,
}) => {
  await mockApi(page);
  await page.goto("/");

  await page.getByRole("link", { name: NOTEPAD }).click();
  const heading = page.getByRole("heading", { level: 1 });
  await expect(page.getByRole("list", { name: "操作" })).toBeVisible();
  await expect(heading).toHaveText(NOTEPAD);
  const url = page.url();

  await page.reload();
  await expect(page.getByRole("list", { name: "操作" })).toBeVisible();
  await expect(heading).toHaveText(NOTEPAD);

  // 契約の受け入れ条件と同じく、index.html を指した URL でも開ける
  await page.goto("about:blank");
  await page.goto(url.replace("/#", "/index.html#"));
  await expect(heading).toHaveText(NOTEPAD);
  await expect(page.getByRole("list", { name: "操作" })).toBeVisible();

  await page.goto("about:blank");
  await page.goto(`/#/procedures/${encodeURIComponent(NOTEPAD)}`);
  await expect(heading).toHaveText(NOTEPAD);
});

test("DETAIL-NAME-02 DETAIL-OP-06 呼ぶ手順の名前から、その中身に移る", async ({
  page,
}) => {
  await mockApi(page);
  await page.goto("/#/procedures/C");

  await expect(page.getByRole("list", { name: "渡す値" })).toHaveText(
    "ms ＝ 1000",
  );
  await page
    .getByRole("list", { name: "操作" })
    .getByRole("link", { name: "W" })
    .click();

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("W");
  await expect(page.getByLabel("ms（integer）")).toBeVisible();
});

test("APP-URL-04 ない名前は、ないことと一覧に戻る手段", async ({ page }) => {
  await mockApi(page);
  await page.goto("/#/procedures/NoSuch");

  await expect(page.getByRole("alert")).toHaveText(
    "この名前の手順はありません。",
  );
  await page.getByRole("link", { name: "一覧に戻る" }).click();
  await expect(page.getByRole("list", { name: "手順" })).toBeVisible();
});

for (const hash of [
  "#/nothing",
  "#/procedures/%E3%81",
  "#/procedures/%",
  "#/procedures/.",
  "#/procedures/..",
  "#/procedures/%2E%2E",
]) {
  test(`APP-URL-05 APP-URL-06 APP-URL-07 ${hash} でも画面が出て、別のパスを呼ばない`, async ({
    page,
  }) => {
    const apiPaths: string[] = [];
    page.on("request", (request) => {
      const { pathname } = new URL(request.url());
      if (pathname.startsWith("/api")) apiPaths.push(pathname);
    });
    await mockApi(page);

    await page.goto(`/${hash}`);

    await expect(page.getByRole("link", { name: "一覧に戻る" })).toBeVisible();
    expect(apiPaths).toEqual([]);
  });
}
