// 画面の場所と、データの読み方（docs/spec/web/open.md）
import { focusManager, onlineManager } from "@tanstack/react-query";
import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";

import { type Call, json, mockServer, problem } from "../support/mockServer";
import { detailPath, renderApp, renderAtHash } from "../support/renderApp";

const NAMES = ["W", "メモ帳 #1 ?50%", "a%2Fb", "{name}", "a&b=c;d", "$& 😀"];

/** 一覧と、NAMES の中身を返すモック */
function serve(): Call[] {
  return mockServer((call) => {
    if (call.url.pathname === "/api/procedures") {
      return json({
        procedures: NAMES.map((name) => ({
          name,
          description: "",
          operation_count: 1,
        })),
      });
    }
    const name = decodeURIComponent(
      call.url.pathname.slice("/api/procedures/".length),
    );
    return NAMES.includes(name)
      ? json({
          name,
          operations: [{ operation: "take_screenshot", arguments: {} }],
        })
      : problem(404, "procedure_not_found");
  });
}

const heading = (name: string) =>
  screen.findByRole("heading", { level: 1, name });

afterEach(() => {
  window.history.replaceState(null, "", "/");
  focusManager.setFocused(undefined);
  onlineManager.setOnline(true);
});

// 画面の場所
it.each(["", "#/"])("APP-SEQ-01 # の後ろが「%s」なら一覧", async (hash) => {
  const calls = serve();
  renderAtHash(hash);

  expect(await heading("手順の一覧")).toBeInTheDocument();
  await screen.findByRole("list", { name: "手順" });
  expect(calls.map((call) => call.url.pathname)).toEqual(["/api/procedures"]);
});

it.each(NAMES)(
  "一覧で「%s」を選ぶと同じ名前の中身が開き、開き直しても同じ",
  async (name) => {
    const calls = serve();
    const first = renderAtHash("#/");
    const list = await screen.findByRole("list", { name: "手順" });
    const links = within(list).getAllByRole("link");

    await first.user.click(links[NAMES.indexOf(name)] as HTMLElement);

    await screen.findByRole("list", { name: "操作" });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(name);
    expect(calls.at(-1)?.url.pathname).toBe(
      `/api/procedures/${encodeURIComponent(name)}`,
    );
    const { hash } = window.location;
    expect(hash.startsWith("#/procedures/")).toBe(true);

    first.unmount();
    renderAtHash(hash);
    await screen.findByRole("list", { name: "操作" });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(name);
  },
);

it.each(NAMES)(
  "encodeURIComponent した「%s」の URL を貼って開ける",
  async (name) => {
    serve();
    renderAtHash(`#${detailPath(name)}`);

    await screen.findByRole("list", { name: "操作" });

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(name);
  },
);

it("ない名前の URL は、ないことと一覧に戻るリンク", async () => {
  serve();
  renderAtHash("#/procedures/NoSuch");

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "この名前の手順はありません",
  );
  expect(screen.getByRole("link", { name: "一覧に戻る" })).toBeInTheDocument();
});

it.each(["#/nothing", "#/procedures", "#/procedures/a/b"])(
  "知らない形 %s は、このページはないと出し、API を呼ばない",
  async (hash) => {
    const calls = serve();
    renderAtHash(hash);

    expect(
      await screen.findByText("このページはありません。"),
    ).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  },
);

it.each(["#/procedures/%E3%81", "#/procedures/%", "#/%ZZ"])(
  "壊れたパーセントエンコード %s でも、画面が真っ白にならない",
  async (hash) => {
    serve();
    renderAtHash(hash);

    expect(
      await screen.findByRole("link", { name: "一覧に戻る" }),
    ).toBeInTheDocument();
  },
);

it.each([".", "..", "%2E", "%2E%2E"])(
  "名前が %s の URL は、ほかの手順も別のパスも呼ばない",
  async (segment) => {
    const calls = serve();
    renderAtHash(`#/procedures/${segment}`);

    await waitFor(() => {
      expect(
        screen.getByRole("link", { name: "一覧に戻る" }),
      ).toBeInTheDocument();
    });

    expect(calls).toHaveLength(0);
  },
);

it("#/new は作る画面で、new という名前の中身とは別", async () => {
  const calls = serve();
  const first = renderAtHash("#/new");

  expect(await heading("手順を作る")).toBeInTheDocument();
  expect(calls).toHaveLength(0);

  first.unmount();
  renderAtHash("#/procedures/new");
  await screen.findByRole("alert");
  expect(calls.at(-1)?.url.pathname).toBe("/api/procedures/new");
});

it.each(NAMES)(
  "「%s」の直す画面の URL を開くと、その手順を読んで出す",
  async (name) => {
    const calls = serve();
    renderAtHash(`#${detailPath(name)}/edit`);

    const editor = await screen.findByRole<HTMLTextAreaElement>("textbox", {
      name: "手順の JSON",
    });

    expect(JSON.parse(editor.value)).toMatchObject({ name });
    expect(calls.at(-1)?.url.pathname).toBe(
      `/api/procedures/${encodeURIComponent(name)}`,
    );
  },
);

// 画面の中の例外
it("描くときの例外は、中身を出さずにエラーと戻るリンクを出す", async () => {
  // 欄の確かめを通るが、描けない値（object の説明）を持つ応答
  mockServer(() =>
    json({
      name: "P",
      parameters: [{ name: "p", type: "string", description: { a: 1 } }],
      operations: [],
    }),
  );
  renderApp(detailPath("P"));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "画面でエラーが起きました。",
  );
  expect(screen.getByRole("link", { name: "一覧に戻る" })).toBeInTheDocument();
});

// データの読み方
it("画面を開くたびに読む", async () => {
  const calls = serve();
  const { user, router } = renderApp();
  await user.click(await screen.findByRole("link", { name: "W" }));
  await screen.findByRole("list", { name: "操作" });
  router.history.back();
  await screen.findByRole("list", { name: "手順" });
  router.history.forward();
  await screen.findByRole("list", { name: "操作" });

  expect(calls.map((call) => call.url.pathname)).toEqual([
    "/api/procedures",
    "/api/procedures/W",
    "/api/procedures",
    "/api/procedures/W",
  ]);
});

it("失敗しても、自動で呼び直さない", async () => {
  const calls = mockServer(() => problem(500, "internal_error"));
  renderApp();

  await screen.findByRole("alert");

  expect(calls).toHaveLength(1);
});

it("前面に戻っても、ネットワークが戻っても、読み直さない", async () => {
  const calls = serve();
  renderApp();
  await screen.findByRole("list", { name: "手順" });

  focusManager.setFocused(false);
  focusManager.setFocused(true);
  onlineManager.setOnline(false);
  onlineManager.setOnline(true);
  await screen.findByRole("list", { name: "手順" });

  expect(calls).toHaveLength(1);
});

it("オフラインでも、呼び出しを止めない", async () => {
  const calls = serve();
  onlineManager.setOnline(false);
  renderApp();

  expect(await screen.findByRole("list", { name: "手順" })).toBeVisible();
  expect(calls).toHaveLength(1);
});
