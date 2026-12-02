// 操作の出し方（docs/design/procedure-detail.md の DETAIL-OP・DETAIL-NAME）
import { screen, within } from "@testing-library/react";
import { expect, it } from "vitest";

import type { Operation } from "@/features/procedures/types";

import { json, mockServer } from "../../support/mockServer";
import { detailPath, renderApp } from "../../support/renderApp";

async function showOperation(operation: Operation): Promise<HTMLElement> {
  mockServer(() => json({ name: "P", operations: [operation] }));
  renderApp(detailPath("P"));
  const list = await screen.findByRole("list", { name: "操作" });
  return list.firstElementChild as HTMLElement;
}

const ref = (parameter: string) => ({ parameter });

// 操作の出し方
it.each([
  {
    id: "DETAIL-OP-01",
    operation: "take_screenshot",
    args: {},
    text: "1.take_screenshot",
  },
  {
    id: "DETAIL-OP-02",
    operation: "press_key",
    args: { key: "KeyA" },
    text: "1.press_keyKeyA",
  },
  {
    id: "DETAIL-OP-03",
    operation: "tap_screen",
    args: { x: 10, y: 20 },
    text: "1.tap_screen位置 (10, 20)",
  },
  {
    id: "DETAIL-OP-04",
    operation: "wait",
    args: { milliseconds: 20000 },
    text: "1.wait20000 ミリ秒",
  },
  {
    id: "DETAIL-OP-05",
    operation: "call_procedure",
    args: { name: "A" },
    text: "1.call_procedure呼ぶ手順 A",
  },
])(
  "$id $operation の番号・名前・引数を出す",
  async ({ operation, args, text }) => {
    const row = await showOperation({ operation, arguments: args });

    expect(row.textContent).toBe(text);
  },
);

it("DETAIL-OP-06 渡す値を並べ、文字は引用符で囲んで整数と見分ける", async () => {
  const row = await showOperation({
    operation: "call_procedure",
    arguments: {
      name: "W",
      values: { ms: 1000, text: "1000", constructor: ref("ms") },
    },
  });

  const values = within(row).getByRole("list", { name: "渡す値" });

  expect(
    within(values)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual(["ms ＝ 1000", 'text ＝ "1000"', "constructor ＝ パラメータ ms"]);
});

it.each([
  { operation: "press_key", args: { key: ref("p") } },
  { operation: "tap_screen", args: { x: ref("p"), y: 2 } },
  { operation: "wait", args: { milliseconds: ref("p") } },
  {
    operation: "call_procedure",
    args: { name: "A", values: { v: ref("p") } },
  },
])(
  "DETAIL-OP-07 $operation の参照は、パラメータの札で出す",
  async ({ operation, args }) => {
    const row = await showOperation({ operation, arguments: args });

    const badge = within(row).getByText("p").parentElement;

    expect(badge).toHaveTextContent("パラメータ p");
    expect(badge).toHaveClass("border-dashed");
    expect(row).not.toHaveTextContent("{");
  },
);

it("DETAIL-OP-07 書いたとおりの値には、パラメータの札を付けない", async () => {
  const row = await showOperation({
    operation: "press_key",
    arguments: { key: "KeyA" },
  });

  expect(row).not.toHaveTextContent("パラメータ");
  expect(within(row).getByText("KeyA")).not.toHaveClass("border-dashed");
});

it.each(["run_command", "constructor"])(
  "DETAIL-OP-08 知らない操作 %s は、名前と引数の JSON を出す",
  async (operation) => {
    const row = await showOperation({
      operation,
      arguments: { command: "x", retry: 2 },
    });

    expect(row.textContent).toBe(`1.${operation}{"command":"x","retry":2}`);
  },
);

it.each([
  { operation: "take_screenshot", args: { region: 1 } },
  { operation: "press_key", args: { key: "KeyA", times: 2 } },
  { operation: "press_key", args: {} },
  { operation: "tap_screen", args: { x: "1", y: 2 } },
  { operation: "wait", args: { milliseconds: { parameter: "a", other: 1 } } },
  { operation: "call_procedure", args: { values: {} } },
  { operation: "call_procedure", args: { name: "A", values: { a: [1] } } },
])(
  "DETAIL-OP-09 $operation の引数が知っている形でなければ、JSON で出す",
  async ({ operation, args }) => {
    const row = await showOperation({ operation, arguments: args });

    expect(row.textContent).toBe(`1.${operation}${JSON.stringify(args)}`);
  },
);

it.each([".", ".."])(
  "DETAIL-NAME-01 呼ぶ手順の名前が %s なら、リンクにしない",
  async (name) => {
    const row = await showOperation({
      operation: "call_procedure",
      arguments: { name },
    });

    expect(within(row).queryByRole("link")).toBeNull();
    expect(row).toHaveTextContent("この名前の手順は、画面では開けません");
  },
);

it("DETAIL-NAME-02 呼ぶ手順の名前は、その手順の中身へのリンク", async () => {
  const row = await showOperation({
    operation: "call_procedure",
    arguments: { name: "メモ帳 #1 ?50%" },
  });

  const link = within(row).getByRole("link", { name: "メモ帳 #1 ?50%" });

  expect(decodeURIComponent(link.getAttribute("href") ?? "")).toBe(
    "/procedures/メモ帳 #1 ?50%",
  );
});
