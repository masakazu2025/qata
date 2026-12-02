// 再生の流れ（docs/design/procedure-run.md）
import { crc32, deflateSync } from "node:zlib";

import { expect, test } from "@playwright/test";

import { mockApi } from "./mockApi";

/** 決まった大きさの灰色の PNG */
function grayPng(width: number, height: number): Buffer {
  const chunk = (type: string, data: Buffer) => {
    const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const checksum = Buffer.alloc(4);
    checksum.writeUInt32BE(crc32(body));
    return Buffer.concat([length, body, checksum]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.writeUInt8(8, 8); // 1 画素 8 ビットの灰色
  const rows = Buffer.alloc((width + 1) * height, 128);
  for (let y = 0; y < height; y += 1) rows.writeUInt8(0, y * (width + 1));
  return Buffer.concat([
    Buffer.from("89504e470d0a1a0a", "hex"),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

test("RUN-SEQ-03 RUN-STATE-09 RUN-CONFIRM-05 キーボードだけで、値を入れて確かめて再生する", async ({
  page,
}) => {
  const bodies: unknown[] = [];
  let release: () => void = () => undefined;
  const held = new Promise<void>((done) => {
    release = done;
  });
  await mockApi(page, async (route) => {
    bodies.push(route.request().postDataJSON());
    await held;
    await route.fulfill({
      json: {
        outcome: "completed",
        procedure_name: "W",
        operation_count: 1,
        images: [],
      },
    });
  });
  await page.goto("/#/procedures/W");

  await page.getByLabel("ms（integer）").fill("1000");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "取りやめる" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "始める" })).toBeFocused();
  await page.keyboard.press("Enter");

  const result = page.getByRole("region", { name: "再生の結果" });
  await expect(result).toHaveText("再生しています");
  await expect(page.getByRole("button", { name: "再生する" })).toBeDisabled();
  release();
  await expect(result).toContainText("手順 W を再生しました（操作 1 個）");
  await expect(result).toContainText("撮った画像はありません");
  expect(bodies).toEqual([{ values: { ms: 1000 } }]);
});

test("RUN-RESULT-01 撮った画像は、番号を付けて画面の幅に収まる", async ({
  page,
}) => {
  await page.setViewportSize({ width: 400, height: 700 });
  const data = grayPng(1920, 1080).toString("base64");
  const image = { media_type: "image/png", data };
  await mockApi(page, (route) =>
    route.fulfill({
      json: {
        outcome: "completed",
        procedure_name: "C",
        operation_count: 2,
        images: [image, image],
      },
    }),
  );
  await page.goto("/#/procedures/C");

  await page.getByRole("button", { name: "再生する" }).click();
  await page.getByRole("button", { name: "始める" }).click();

  for (const name of ["撮った画像 1", "撮った画像 2"]) {
    const shown = page.getByRole("img", { name });
    await expect(shown).toBeVisible();
    // 読み込めた画像で、幅に収まる
    expect(
      await shown.evaluate((element: HTMLImageElement) => element.naturalWidth),
    ).toBe(1920);
    const box = await shown.boundingBox();
    expect(box?.width).toBeLessThanOrEqual(400);
    expect(box?.width).toBeGreaterThan(200);
  }
  const isScrollingSideways = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(isScrollingSideways).toBe(false);
});

test("RUN-STATE-04 始めるをダブルクリックしても、呼ぶのは一回", async ({
  page,
}) => {
  let posts = 0;
  let release: () => void = () => undefined;
  const held = new Promise<void>((done) => {
    release = done;
  });
  await mockApi(page, async (route) => {
    posts += 1;
    await held;
    await route.abort("connectionreset");
  });
  await page.goto("/#/procedures/C");

  await page.getByRole("button", { name: "再生する" }).click();
  await page.getByRole("button", { name: "始める" }).dblclick();

  const result = page.getByRole("region", { name: "再生の結果" });
  await expect(result).toHaveText("再生しています");
  release();
  await expect(result).toContainText("再生の結果が返りませんでした");
  expect(posts).toBe(1);
});

test("RUN-RESULT-05 接続が切れたら、返らなかったことを出す", async ({
  page,
}) => {
  await mockApi(page, (route) => route.abort("connectionreset"));
  await page.goto("/#/procedures/C");

  await page.getByRole("button", { name: "再生する" }).click();
  await page.getByRole("button", { name: "始める" }).click();

  await expect(page.getByRole("region", { name: "再生の結果" })).toContainText(
    "再生の結果が返りませんでした",
  );
});
