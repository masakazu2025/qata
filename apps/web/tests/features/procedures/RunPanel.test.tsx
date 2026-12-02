// 再生の確かめ・状態・送る本文（docs/design/procedure-run.md）
import { onlineManager } from "@tanstack/react-query";
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import type { Parameter } from "@/features/procedures/types";

import {
  type Call,
  deferred,
  json,
  mockServer,
  problem,
  unreachable,
} from "../../support/mockServer";
import { detailPath, renderApp } from "../../support/renderApp";

const completed = {
  outcome: "completed",
  procedure_name: "W",
  operation_count: 1,
  images: [],
};

const parameters: Parameter[] = [
  { name: "ms", type: "integer" },
  { name: "text", type: "string" },
];

interface Options {
  parameters?: Parameter[] | undefined;
  run?: () => Response | Promise<Response>;
}

async function open(options: Options = {}) {
  const calls = mockServer((call) => {
    if (call.method === "POST")
      return (options.run ?? (() => json(completed)))();
    if (call.url.pathname === "/api/procedures") {
      return json({ procedures: [] });
    }
    return json({
      name: "W",
      ...("parameters" in options
        ? { parameters: options.parameters }
        : { parameters }),
      operations: [{ operation: "take_screenshot", arguments: {} }],
    });
  });
  const view = renderApp(detailPath("W"));
  await screen.findByRole("list", { name: "操作" });
  const posts = (): Call[] => calls.filter((call) => call.method === "POST");
  return { ...view, posts };
}

const runButton = () => screen.getByRole("button", { name: "再生する" });
const startButton = () => screen.getByRole("button", { name: "始める" });
const msField = () => screen.getByLabelText("ms（integer）");
const textField = () => screen.getByLabelText("text（string）");
const result = () => screen.getByRole("region", { name: "再生の結果" });

// 再生の確かめ
it("RUN-SEQ-01 RUN-STATE-01 再生するを押すと確かめの表示を出し、まだ呼ばない", async () => {
  const { user, posts } = await open();
  await user.type(msField(), "1000");

  await user.click(runButton());

  expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  expect(posts()).toHaveLength(0);
});

it("RUN-CONFIRM-01 RUN-CONFIRM-02 RUN-CONFIRM-03 RUN-CONFIRM-04 RUN-CONFIRM-05 表示の中身と、初めのフォーカス", async () => {
  const { user } = await open({ parameters: undefined });

  await user.click(runButton());

  const dialog = screen.getByRole("alertdialog");
  expect(dialog).toHaveAccessibleName("手順「W」を再生しますか");
  for (const text of [
    "再生を始めると、この端末で、手順の操作（キー・タップ）がそのまま送られます。",
    "キーは前面のウィンドウ（このブラウザのことがあります）に届き、タップはその位置に表示されているものに届きます。",
    "手順の初めに、テストするアプリのウィンドウをタップする操作を置くと、そのウィンドウが前面になります。",
  ]) {
    expect(within(dialog).getByText(text)).toBeInTheDocument();
  }
  expect(startButton()).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "取りやめる" })).toHaveFocus();
});

it.each(["button", "escape"])(
  "RUN-SEQ-02 RUN-STATE-05 取りやめる（%s）と、呼ばない",
  async (how) => {
    const { user, posts } = await open({ parameters: undefined });
    await user.click(runButton());

    if (how === "button") {
      await user.click(screen.getByRole("button", { name: "取りやめる" }));
    } else {
      await user.keyboard("{Escape}");
    }

    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(posts()).toHaveLength(0);
    expect(runButton()).toBeEnabled();
  },
);

it("RUN-STATE-02 値に誤りがあれば、欄に出して、確かめの表示も呼び出しもしない", async () => {
  const { user, posts } = await open();
  await user.type(msField(), "abc");

  await user.click(runButton());

  expect(msField()).toHaveAttribute("aria-invalid", "true");
  expect(msField()).toHaveAccessibleDescription(/整数でありません/);
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(posts()).toHaveLength(0);

  await user.type(msField(), "d");
  expect(msField()).toHaveAttribute("aria-invalid", "false");
  expect(screen.queryByRole("alert")).toBeNull();
});

it("RUN-SEQ-03 RUN-STATE-04 RUN-BODY-01 始めるを押すと、すべての値を一回だけ送る", async () => {
  const { user, posts } = await open();
  await user.type(msField(), "1000{Enter}");
  expect(posts()).toHaveLength(0);

  await user.dblClick(startButton());

  expect(await within(result()).findByText(/再生しました/)).toBeVisible();
  expect(posts()).toHaveLength(1);
  const [post] = posts() as [Call];
  expect(post.url.pathname).toBe("/api/procedures/W/runs");
  expect(post.contentType).toBe("application/json");
  expect(JSON.parse(post.body)).toEqual({ values: { ms: 1000, text: "" } });
});

it("RUN-BODY-02 パラメータがなければ、本文は空の object", async () => {
  const { user, posts } = await open({ parameters: undefined });
  await user.click(runButton());

  await user.click(startButton());

  await within(result()).findByText(/再生しました/);
  const [post] = posts() as [Call];
  expect(post.body).toBe("{}");
  expect(post.contentType).toBe("application/json");
});

// 再生中と、その後
it("RUN-STATE-07 RUN-STATE-09 返るまで再生中を出して押せなくし、前の結果を消して置き換える", async () => {
  const second = deferred();
  let runs = 0;
  const { user } = await open({
    run: () => {
      runs += 1;
      return runs === 1 ? json(completed) : second.promise;
    },
  });
  await user.type(msField(), "1");
  await user.click(runButton());
  await user.click(startButton());
  await within(result()).findByText(/再生しました/);

  await user.click(runButton());
  await user.click(startButton());

  expect(within(result()).getByText("再生しています")).toBeInTheDocument();
  expect(within(result()).queryByText(/再生しました/)).toBeNull();
  expect(runButton()).toBeDisabled();
  expect(msField()).toBeDisabled();
  expect(textField()).toBeDisabled();

  second.resolve(
    json({
      outcome: "stopped",
      procedure_name: "W",
      operation_count: 1,
      stopped_at: [
        { procedure_name: "W", operation_number: 1, operation: "wait" },
      ],
      code: "invalid_arguments",
    }),
  );
  expect(await within(result()).findByText(/途中で止まりました/)).toBeVisible();
  expect(within(result()).queryByText("再生しています")).toBeNull();
  expect(runButton()).toBeEnabled();
});

it("RUN-STATE-06 再生中は、再生するを押しても何も起きない", async () => {
  const response = deferred();
  const { user, posts } = await open({
    parameters: undefined,
    run: () => response.promise,
  });
  await user.click(runButton());
  await user.click(startButton());

  await user.click(runButton());

  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(posts()).toHaveLength(1);
});

it("RUN-STATE-10 一時間返らなくても、画面の側で打ち切らない", async () => {
  const response = deferred();
  const { user, posts } = await open({
    parameters: undefined,
    run: () => response.promise,
  });
  await user.click(runButton());

  // 本文の読み取りが使う setImmediate は止めず、時間切れに使う時計だけを進める
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  fireEvent.click(startButton());
  act(() => {
    vi.advanceTimersByTime(60 * 60 * 1000);
  });
  vi.useRealTimers();
  await act(() => Promise.resolve());

  expect(posts()).toHaveLength(1);
  expect(within(result()).getByText("再生しています")).toBeInTheDocument();
  response.resolve(json(completed));
  expect(await within(result()).findByText(/再生しました/)).toBeVisible();
});

it("RUN-STATE-08 RUN-STATE-11 RUN-STATE-03 移っても取り消さず、戻ると入力も結果もない", async () => {
  const response = deferred();
  const { user, posts, router } = await open({ run: () => response.promise });
  await user.type(msField(), "5");
  await user.click(runButton());
  await user.click(startButton());

  await user.click(screen.getByRole("link", { name: "一覧に戻る" }));
  await screen.findByRole("heading", { name: "手順の一覧" });
  response.resolve(json(completed));
  router.history.back();
  await screen.findByRole("list", { name: "操作" });

  expect(posts()).toHaveLength(1);
  expect(msField()).toHaveValue("");
  expect(runButton()).toBeEnabled();
  expect(result()).toBeEmptyDOMElement();
});

// 再生の呼び方
afterEach(() => {
  vi.useRealTimers();
  onlineManager.setOnline(true);
});

/** 始めるを押してから、時計を十分進める（呼び直しがあれば、その間に出る） */
async function startAndWait() {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  fireEvent.click(startButton());
  for (let minute = 0; minute < 5; minute += 1) {
    await act(async () => {
      vi.advanceTimersByTime(60 * 1000);
      await new Promise((done) => setImmediate(done));
    });
  }
  vi.useRealTimers();
}

it.each([
  { label: "返らなかった", respond: unreachable },
  { label: "エラーが返った", respond: () => problem(500, "internal_error") },
])("RUN-STATE-12 $label ときも、自動で呼び直さない", async ({ respond }) => {
  const { user, posts } = await open({ parameters: undefined, run: respond });
  await user.click(runButton());

  await startAndWait();

  expect(posts()).toHaveLength(1);
  expect(
    await within(result()).findByText(/返りませんでした|断られました/),
  ).toBeVisible();
});

it("RUN-STATE-13 オフラインでもすぐ呼び、オンラインに戻っても送り直さない", async () => {
  const { user, posts } = await open({ parameters: undefined });
  onlineManager.setOnline(false);
  await user.click(runButton());

  await user.click(startButton());

  expect(await within(result()).findByText(/再生しました/)).toBeVisible();
  expect(posts()).toHaveLength(1);
  await act(async () => {
    onlineManager.setOnline(true);
    await new Promise((done) => setTimeout(done, 50));
  });
  expect(posts()).toHaveLength(1);
});
