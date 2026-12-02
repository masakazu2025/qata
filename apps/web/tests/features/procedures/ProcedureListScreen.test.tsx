// 手順の一覧（docs/design/procedure-list.md）
import { screen, within } from "@testing-library/react";
import { expect, it } from "vitest";

import type { ProcedureSummary } from "@/features/procedures/types";

import {
  deferred,
  json,
  mockServer,
  problem,
  unreachable,
} from "../../support/mockServer";
import { renderApp } from "../../support/renderApp";

const summaries: ProcedureSummary[] = [
  { name: "b", description: "二つ目\nの行", operation_count: 2 },
  { name: "a", description: "", operation_count: 1 },
];

const list = (procedures: ProcedureSummary[]) => () => json({ procedures });

// 手順の一覧
it("LIST-VIEW-01 LIST-STATE-01 読み込み中を出し、返ったら一覧にする", async () => {
  const response = deferred();
  mockServer(() => response.promise);
  renderApp();

  expect(await screen.findByText("読み込んでいます")).toBeInTheDocument();

  response.resolve(json({ procedures: summaries }));
  expect(await screen.findByRole("list", { name: "手順" })).toBeVisible();
  expect(screen.queryByText("読み込んでいます")).not.toBeInTheDocument();
});

it("LIST-VIEW-02 返った順に、名前（リンク）・説明・操作の個数を出す", async () => {
  mockServer(list(summaries));
  renderApp();

  const rows = within(
    await screen.findByRole("list", { name: "手順" }),
  ).getAllByRole("listitem");

  expect(rows).toHaveLength(2);
  const [first, second] = rows as [HTMLElement, HTMLElement];
  expect(within(first).getByRole("link", { name: "b" })).toHaveAttribute(
    "href",
    "/procedures/b",
  );
  expect(first).toHaveTextContent("操作 2 個");
  expect(first.querySelector("p")?.textContent).toBe("二つ目\nの行");
  // 説明が空の手順は、説明の段を出さない
  expect(second.querySelectorAll("p")).toHaveLength(1);
  expect(second).toHaveTextContent("操作 1 個");
});

it.each([".", ".."])(
  "LIST-VIEW-03 名前が %s の手順は、リンクにしない",
  async (name) => {
    mockServer(list([{ name, description: "説明", operation_count: 1 }]));
    renderApp();

    const row = await screen.findByRole("listitem");

    expect(within(row).queryByRole("link")).not.toBeInTheDocument();
    expect(row).toHaveTextContent("この名前の手順は、画面では開けません");
    expect(row).toHaveTextContent("操作 1 個");
  },
);

it("LIST-VIEW-04 LIST-STATE-02 手順がなければ、ないことと作る画面に移る手段を出す", async () => {
  mockServer(list([]));
  renderApp();

  expect(
    await screen.findByText("保存した手順がありません。"),
  ).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "手順を作る" })).toBeInTheDocument();
  expect(screen.queryByText(/今は/)).toBeNull();
});

it.each([
  {
    state: "読み込み中",
    respond: () => deferred().promise,
    until: "読み込んでいます",
  },
  { state: "一覧", respond: list(summaries), until: "操作 2 個" },
  { state: "空", respond: list([]), until: "保存した手順がありません。" },
  {
    state: "失敗",
    respond: unreachable,
    until: "qata-server につながりません",
  },
])("EDIT-NAV-01 $state でも、作る画面に移れる", async ({ respond, until }) => {
  mockServer(respond);
  const { user, router } = renderApp();
  await screen.findByText(until);

  await user.click(screen.getByRole("link", { name: "手順を作る" }));

  expect(
    await screen.findByRole("textbox", { name: "手順の JSON" }),
  ).toBeInTheDocument();
  expect(router.history.location.pathname).toBe("/new");
});

it.each([
  {
    id: "LIST-CAUSE-01 LIST-STATE-03",
    respond: () => problem(421, "host_not_allowed", "Host が違います"),
    shown: ["host_not_allowed", "Host が違います"],
  },
  {
    id: "LIST-CAUSE-02",
    respond: () => new Response("<html>", { status: 502 }),
    shown: ["返った内容を読めませんでした（HTTP 502）"],
  },
  {
    id: "LIST-CAUSE-03",
    respond: unreachable,
    shown: ["qata-server につながりません"],
  },
])("$id 読めなかったことと原因を出す", async ({ respond, shown }) => {
  mockServer(respond);
  renderApp();

  const alert = await screen.findByRole("alert");

  expect(alert).toHaveTextContent("手順の一覧を読めませんでした");
  for (const text of shown) expect(alert).toHaveTextContent(text);
});

it("LIST-STATE-05 読み直すを押すと、もう一度読む", async () => {
  const second = deferred();
  const calls = mockServer(() =>
    calls.length === 1 ? problem(500, "internal_error") : second.promise,
  );
  const { user } = renderApp();

  await user.click(await screen.findByRole("button", { name: "読み直す" }));

  expect(await screen.findByText("読み込んでいます")).toBeInTheDocument();
  second.resolve(json({ procedures: summaries }));
  expect(await screen.findByRole("list", { name: "手順" })).toBeVisible();
  expect(calls).toHaveLength(2);
});

it("LIST-STATE-04 画面を離れて開き直すと、前の中身を残さず読み込み中から", async () => {
  const second = deferred();
  let listCalls = 0;
  mockServer((call) => {
    if (call.url.pathname !== "/api/procedures") {
      return problem(404, "procedure_not_found");
    }
    listCalls += 1;
    return listCalls === 1 ? json({ procedures: summaries }) : second.promise;
  });
  const { user } = renderApp();

  await user.click(await screen.findByRole("link", { name: "a" }));
  await user.click(await screen.findByRole("link", { name: "一覧に戻る" }));

  expect(await screen.findByText("読み込んでいます")).toBeInTheDocument();
  expect(screen.queryByRole("list", { name: "手順" })).toBeNull();
  expect(listCalls).toBe(2);
});
