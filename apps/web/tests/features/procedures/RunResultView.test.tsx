// 再生の結果の出し方と、断られる原因（docs/design/procedure-run.md）
import { screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";

import type { RunResult } from "@/features/procedures/types";

import {
  json,
  mockServer,
  problem,
  unreachable,
} from "../../support/mockServer";
import { detailPath, renderApp } from "../../support/renderApp";

/** 再生を最後まで押して、結果の欄を返す */
async function run(respond: () => Response): Promise<HTMLElement> {
  mockServer((call) =>
    call.method === "POST"
      ? respond()
      : json({
          name: "A",
          operations: [{ operation: "take_screenshot", arguments: {} }],
        }),
  );
  const { user } = renderApp(detailPath("A"));
  await user.click(await screen.findByRole("button", { name: "再生する" }));
  await user.click(screen.getByRole("button", { name: "始める" }));
  const region = screen.getByRole("region", { name: "再生の結果" });
  await waitFor(() => {
    expect(region.textContent).not.toMatch(/^(再生しています)?$/);
  });
  return region;
}

const completed = (images: string[]): RunResult => ({
  outcome: "completed",
  procedure_name: "S",
  operation_count: 2,
  images: images.map((data) => ({ media_type: "image/png", data })),
});

// 再生の結果
it("RUN-RESULT-01 再生したことと、画像を返った順に番号を付けて出す", async () => {
  const region = await run(() => json(completed(["Zmlyc3Q=", "c2Vjb25k"])));

  expect(region).toHaveTextContent("手順 S を再生しました（操作 2 個）");
  const images = within(region).getAllByRole("img");
  expect(images.map((image) => image.getAttribute("src"))).toEqual([
    "data:image/png;base64,Zmlyc3Q=",
    "data:image/png;base64,c2Vjb25k",
  ]);
  expect(images.map((image) => image.getAttribute("alt"))).toEqual([
    "撮った画像 1",
    "撮った画像 2",
  ]);
  expect(images[0]).toHaveClass("max-w-full");
  expect(within(region).getByText("撮った画像 2")).toBeInTheDocument();
});

it("RUN-RESULT-02 画像がなければ、ないことを出す", async () => {
  const region = await run(() => json(completed([])));

  expect(region).toHaveTextContent("手順 S を再生しました（操作 2 個）");
  expect(region).toHaveTextContent("撮った画像はありません");
  expect(within(region).queryByRole("img")).toBeNull();
});

it("RUN-RESULT-03 止まった場所（一段ずつ）・code・説明・元に戻していないことを出す", async () => {
  const stopped: RunResult = {
    outcome: "stopped",
    procedure_name: "C",
    operation_count: 2,
    stopped_at: [
      {
        procedure_name: "C",
        operation_number: 2,
        operation: "call_procedure",
      },
      { procedure_name: "A", operation_number: 1, operation: "tap_screen" },
    ],
    code: "agent_unreachable",
    detail: "つながりません",
  };

  const region = await run(() => json(stopped));

  expect(region).toHaveTextContent("手順 C は途中で止まりました");
  expect(
    within(region)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual([
    "手順 C の 2 番目の操作（call_procedure）",
    "手順 A の 1 番目の操作（tap_screen）",
  ]);
  expect(region).toHaveTextContent("agent_unreachable");
  expect(region).toHaveTextContent("つながりません");
  expect(region).toHaveTextContent(
    "止まった操作より前の操作は実行済みで、元に戻していません",
  );
});

it("RUN-RESULT-03 説明がなければ、説明の欄を出さない", async () => {
  const region = await run(() =>
    json({
      outcome: "stopped",
      procedure_name: "A",
      operation_count: 1,
      stopped_at: [
        { procedure_name: "A", operation_number: 1, operation: "wait" },
      ],
      code: "internal_error",
    }),
  );

  expect(within(region).queryByText("説明")).toBeNull();
});

it.each([
  {
    id: "RUN-CAUSE-01",
    status: 409,
    code: "procedure_running",
    detail: "手順 L を再生中です",
  },
  {
    id: "RUN-CAUSE-02",
    status: 404,
    code: "procedure_not_found",
    detail: "ありません",
  },
  {
    id: "RUN-CAUSE-03",
    status: 422,
    code: "procedure_values_mismatch",
    detail: "ms：足りない",
  },
  {
    id: "RUN-CAUSE-04",
    status: 500,
    code: "internal_error",
    detail: undefined,
  },
])(
  "$id RUN-RESULT-04 $code は、断られたことと code と説明を出す",
  async ({ status, code, detail }) => {
    const region = await run(() => problem(status, code, detail));

    expect(region).toHaveTextContent("再生は断られました");
    expect(region).toHaveTextContent(code);
    if (detail === undefined) {
      expect(within(region).queryByText("説明")).toBeNull();
    } else {
      expect(region).toHaveTextContent(detail);
    }
  },
);

it("RUN-RESULT-05 返らなかったら、そのことを出す", async () => {
  const region = await run(unreachable);

  expect(region).toHaveTextContent("再生の結果が返りませんでした");
  expect(region).toHaveTextContent("つながらないか、接続が切れました");
  expect(region).toHaveTextContent("操作の一部が実行されたかもしれません");
});

it.each([
  { status: 502, body: "<html>" },
  { status: 200, body: '{"outcome":"paused","procedure_name":"A"}' },
])(
  "RUN-RESULT-06 読めない応答（HTTP $status）は、分からないことを出す",
  async ({ status, body }) => {
    const region = await run(() => new Response(body, { status }));

    expect(region).toHaveTextContent(
      `返った内容を読めませんでした（HTTP ${String(status)}）`,
    );
    expect(region).toHaveTextContent("再生されたかは分かりません");
  },
);
