// 手順の中身（docs/design/procedure-detail.md）
import { screen, within } from "@testing-library/react";
import { expect, it } from "vitest";

import type { Procedure } from "@/features/procedures/types";

import {
  deferred,
  json,
  mockServer,
  problem,
  unreachable,
} from "../../support/mockServer";
import { detailPath, renderApp } from "../../support/renderApp";

const withParameters: Procedure = {
  name: "W",
  description: "待つ手順",
  parameters: [
    { name: "ms", type: "integer", description: "待つ時間" },
    { name: "key", type: "string" },
  ],
  operations: [
    { operation: "wait", arguments: { milliseconds: { parameter: "ms" } } },
  ],
};

const plain: Procedure = {
  name: "S",
  operations: [{ operation: "take_screenshot", arguments: {} }],
};

// 手順の中身
it("DETAIL-VIEW-01 DETAIL-STATE-01 読み込み中を出し、返ったら中身にする", async () => {
  const response = deferred();
  const calls = mockServer(() => response.promise);
  renderApp(detailPath("W"));

  expect(await screen.findByText("読み込んでいます")).toBeInTheDocument();
  response.resolve(json(withParameters));

  expect(await screen.findByRole("list", { name: "操作" })).toBeVisible();
  expect(calls[0]?.url.pathname).toBe("/api/procedures/W");
});

it("DETAIL-VIEW-02 DETAIL-VIEW-03 名前・説明・パラメータ・再生の欄・操作を出す", async () => {
  mockServer(() => json(withParameters));
  renderApp(detailPath("W"));

  expect(
    await screen.findByRole("heading", { level: 1, name: "W" }),
  ).toBeInTheDocument();
  expect(await screen.findByText("待つ手順")).toBeInTheDocument();
  const parameters = within(
    screen.getByRole("list", { name: "パラメータ" }),
  ).getAllByRole("listitem");
  expect(parameters.map((item) => item.textContent)).toEqual([
    "msinteger待つ時間",
    "keystring",
  ]);
  expect(screen.getByRole("button", { name: "再生する" })).toBeInTheDocument();
  expect(screen.getByRole("list", { name: "操作" })).toHaveTextContent(
    "1.wait",
  );
  expect(screen.getByRole("link", { name: "一覧に戻る" })).toBeInTheDocument();
});

it("DETAIL-VIEW-04 パラメータがなければ、パラメータの節と入力欄を出さない", async () => {
  mockServer(() => json(plain));
  renderApp(detailPath("S"));

  await screen.findByRole("list", { name: "操作" });

  expect(screen.queryByRole("heading", { name: "パラメータ" })).toBeNull();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.getByRole("button", { name: "再生する" })).toBeInTheDocument();
});

it("DETAIL-CAUSE-01 DETAIL-STATE-02 DETAIL-STATE-04 ない手順は、ないことと一覧に戻る手段を出す", async () => {
  mockServer((call) =>
    call.url.pathname === "/api/procedures"
      ? json({ procedures: [] })
      : problem(404, "procedure_not_found", "ありません"),
  );
  const { user } = renderApp(detailPath("NoSuch"));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "この名前の手順はありません",
  );
  await user.click(screen.getByRole("link", { name: "一覧に戻る" }));
  expect(
    await screen.findByRole("heading", { name: "手順の一覧" }),
  ).toBeInTheDocument();
});

it.each([
  {
    id: "DETAIL-CAUSE-02 DETAIL-STATE-03",
    respond: () => problem(403, "origin_not_allowed", "断りました"),
    shown: ["origin_not_allowed", "断りました"],
  },
  {
    id: "DETAIL-CAUSE-03",
    respond: () => json({ name: "W" }),
    shown: ["返った内容を読めませんでした（HTTP 200）"],
  },
  {
    id: "DETAIL-CAUSE-04",
    respond: unreachable,
    shown: ["qata-server につながりません"],
  },
])("$id 読めなかったことと原因を出す", async ({ respond, shown }) => {
  mockServer(respond);
  renderApp(detailPath("W"));

  const alert = await screen.findByRole("alert");

  expect(alert).toHaveTextContent("手順を読めませんでした");
  for (const text of shown) expect(alert).toHaveTextContent(text);
  expect(screen.getByRole("button", { name: "読み直す" })).toBeInTheDocument();
});

it("DETAIL-STATE-05 読み直すを押すと、もう一度読む", async () => {
  const calls = mockServer(() =>
    calls.length === 1 ? unreachable() : json(plain),
  );
  const { user } = renderApp(detailPath("S"));

  await user.click(await screen.findByRole("button", { name: "読み直す" }));

  expect(await screen.findByRole("list", { name: "操作" })).toBeVisible();
  expect(calls).toHaveLength(2);
});

it("DETAIL-STATE-06 ほかの手順に移ると、入力を持ち越さず、移った先を読む", async () => {
  const caller: Procedure = {
    ...withParameters,
    name: "C",
    operations: [{ operation: "call_procedure", arguments: { name: "W" } }],
  };
  const calls = mockServer((call) =>
    json(call.url.pathname.endsWith("/C") ? caller : withParameters),
  );
  const { user } = renderApp(detailPath("C"));

  await user.type(await screen.findByLabelText("ms（integer）"), "5");
  await user.click(screen.getByRole("link", { name: "W" }));

  expect(
    await screen.findByRole("heading", { level: 1, name: "W" }),
  ).toBeInTheDocument();
  expect(await screen.findByLabelText("ms（integer）")).toHaveValue("");
  expect(calls.map((call) => call.url.pathname)).toEqual([
    "/api/procedures/C",
    "/api/procedures/W",
  ]);
});
