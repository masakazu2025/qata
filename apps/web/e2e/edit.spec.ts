// 作る・直す・名前を直す・消すの流れ（docs/design/procedure-edit.md・procedure-rename-delete.md）
import { expect, test } from "@playwright/test";

import { mockStore } from "./mockStore";

const NOTEPAD = "メモ帳 #1 ?50%";

test("APP-URL-08 APP-URL-09 EDIT-NAV-03 EDIT-NAV-05 作って直し、読み直しても同じ画面", async ({
  page,
  baseURL,
}) => {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  const sent = await mockStore(page);
  await page.goto("/");
  await page.getByRole("link", { name: "手順を作る" }).click();
  await expect(page).toHaveURL(/#\/new$/);

  const editor = page.getByRole("textbox", { name: "手順の JSON" });
  const text = JSON.stringify({
    name: NOTEPAD,
    operations: [{ operation: "wait", arguments: { milliseconds: 100 } }],
  });
  await editor.fill(`${text}\n`);
  await page.getByRole("button", { name: "保存する" }).click();

  await expect(page.getByRole("heading", { level: 1 })).toHaveText(NOTEPAD);
  await expect(page.getByRole("list", { name: "操作" })).toContainText(
    "100 ミリ秒",
  );
  expect(sent.at(-1)).toEqual({
    method: "POST",
    path: "/api/procedures",
    contentType: "application/json",
    body: `${text}\n`,
  });

  await page.getByRole("link", { name: "直す", exact: true }).click();
  await expect(editor).toHaveValue(/\n {2}"name": /);
  const url = page.url();
  await page.reload();
  await expect(editor).toHaveValue(/\n {2}"name": /);
  expect(page.url()).toBe(url);
  await editor.fill((await editor.inputValue()).replace("100", "200"));
  await page.getByRole("button", { name: "保存する" }).click();
  await expect(page.getByRole("list", { name: "操作" })).toContainText(
    "200 ミリ秒",
  );
  expect(sent.at(-1)?.path).toBe(
    `/api/procedures/${encodeURIComponent(NOTEPAD)}`,
  );
  expect(urls.filter((each) => new URL(each).origin !== baseURL)).toEqual([]);
});

test("MANAGE-NAME-01 MANAGE-NAME-04 MANAGE-VIEW-04 キーボードで名前を直し、消す", async ({
  page,
}) => {
  const sent = await mockStore(page, [NOTEPAD]);
  await page.goto(`/#/procedures/${encodeURIComponent(NOTEPAD)}`);

  await page.getByRole("button", { name: "名前を直す" }).press("Enter");
  const input = page.getByRole("textbox", { name: "新しい名前" });
  await input.fill(`${NOTEPAD} 改`);
  await input.press("Enter");

  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toHaveText(`${NOTEPAD} 改`);
  await expect(page).toHaveURL(
    new RegExp(`${encodeURIComponent(`${NOTEPAD} 改`).replace(/\?/g, "\\?")}$`),
  );
  await page.reload();
  await expect(heading).toHaveText(`${NOTEPAD} 改`);

  const open = page.getByRole("button", { name: "消す", exact: true });
  await open.press("Enter");
  const dialog = page.getByRole("alertdialog");
  const cancel = dialog.getByRole("button", { name: "取りやめる" });
  await expect(cancel).toBeFocused();
  // 初めのフォーカスのまま Enter を押しても、消さない
  await page.keyboard.press("Enter");
  await expect(dialog).toBeHidden();
  await expect(open).toBeFocused();
  expect(sent.filter((each) => each.method === "DELETE")).toHaveLength(0);

  await open.click();
  await dialog.getByRole("button", { name: "消す" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "手順の一覧",
  );
  await expect(page.getByText("保存した手順がありません。")).toBeVisible();
});

test("EDIT-CAUSE-02 EDIT-NAV-06 断られたら文字を残し、取りやめると一覧に戻る", async ({
  page,
}) => {
  await mockStore(page, ["S1"]);
  await page.goto("/#/new");
  const editor = page.getByRole("textbox", { name: "手順の JSON" });
  await editor.fill('{"name":"S1","operations":[]}');
  await page.getByRole("button", { name: "保存する" }).click();

  await expect(page.getByRole("alert")).toContainText(
    "procedure_already_exists",
  );
  await expect(editor).toHaveValue('{"name":"S1","operations":[]}');
  await page.getByRole("button", { name: "取りやめる" }).click();
  await expect(page.getByRole("list", { name: "手順" })).toBeVisible();
});
