// 消す（docs/design/procedure-rename-delete.md）と、中身の画面の操作
import { fireEvent, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";

import {
  deferred,
  json,
  mockServer,
  problem,
  unreachable,
} from "../../support/mockServer";
import { saved, serveProcedures, settle } from "../../support/procedureServer";
import { detailPath, renderApp } from "../../support/renderApp";

const NAME = "メモ帳 #1 ?50%";
const noContent = () => new Response(null, { status: 204 });
const queryDialog = () => screen.queryByRole("alertdialog");

async function openDialog(name = "W") {
  const view = renderApp(detailPath(name));
  await view.user.click(await screen.findByRole("button", { name: "消す" }));
  const dialog = await screen.findByRole("alertdialog");
  const button = (label: string) =>
    within(dialog).getByRole("button", { name: label });
  return { ...view, dialog, button };
}

it("MANAGE-VIEW-03 MANAGE-VIEW-04 MANAGE-STATE-01 名前と戻せないことを出し、初めのフォーカスは取りやめる", async () => {
  const { writes } = serveProcedures(noContent);
  const { dialog, button } = await openDialog(NAME);

  expect(dialog).toHaveTextContent(NAME);
  expect(dialog).toHaveTextContent("消すと元に戻せません。");
  expect(button("消す")).toBeEnabled();
  expect(button("取りやめる")).toHaveFocus();
  expect(writes()).toHaveLength(0);
});

it("MANAGE-BODY-02 MANAGE-SEQ-03 MANAGE-NAME-04 MANAGE-STATE-07 本文なしの DELETE をして、一覧に移る", async () => {
  const { writes } = serveProcedures(noContent);
  const { button, user, router } = await openDialog(NAME);

  await user.click(button("消す"));

  await screen.findByRole("heading", { level: 1, name: "手順の一覧" });
  expect(router.history.location.pathname).toBe("/");
  expect(queryDialog()).toBeNull();
  expect(writes()).toHaveLength(1);
  expect(writes()[0]).toMatchObject({
    method: "DELETE",
    contentType: null,
    body: "",
  });
  expect(writes()[0]?.url.pathname).toBe(
    `/api/procedures/${encodeURIComponent(NAME)}`,
  );
});

it("MANAGE-NAME-05 消せた後に戻っても、消した手順の画面には戻らない", async () => {
  serveProcedures(noContent);
  const { user, router } = renderApp("/new");
  await screen.findByRole("heading", { level: 1, name: "手順を作る" });
  router.history.push(detailPath("W"));
  await user.click(await screen.findByRole("button", { name: "消す" }));
  const dialog = await screen.findByRole("alertdialog");
  await user.click(within(dialog).getByRole("button", { name: "消す" }));
  await screen.findByRole("heading", { level: 1, name: "手順の一覧" });

  router.history.back();

  expect(
    await screen.findByRole("heading", { level: 1, name: "手順を作る" }),
  ).toBeInTheDocument();
});

it("MANAGE-VIEW-06 MANAGE-STATE-02 MANAGE-STATE-05 MANAGE-STATE-06 呼んでいる間は押せず閉じず、一回だけ呼ぶ", async () => {
  const response = deferred();
  const { writes } = serveProcedures(() => response.promise);
  const { button, user } = await openDialog();

  const confirm = button("消す");
  fireEvent.click(confirm);
  fireEvent.click(confirm);

  expect(await screen.findByText("消しています")).toBeInTheDocument();
  expect(button("消す")).toBeDisabled();
  expect(button("取りやめる")).toBeDisabled();
  await user.keyboard("{Escape}");
  expect(queryDialog()).toBeInTheDocument();
  await settle();
  expect(writes()).toHaveLength(1);
});

const UNKNOWN = "消されたかどうか分かりません。";

it.each([
  {
    id: "MANAGE-CAUSE-05 MANAGE-SEQ-04",
    respond: () => problem(409, "procedure_in_use", "呼んでいる手順：C"),
    shown: ["消すのは断られました", "procedure_in_use", "呼んでいる手順：C"],
  },
  {
    id: "MANAGE-CAUSE-06",
    respond: () => problem(404, "procedure_not_found"),
    shown: ["消すのは断られました", "procedure_not_found"],
  },
  {
    id: "MANAGE-CAUSE-07 204 でない 2xx",
    respond: () => json({ name: "W" }),
    shown: ["返った内容を読めませんでした（HTTP 200）", UNKNOWN],
  },
  {
    id: "MANAGE-CAUSE-07 Problem でないエラー",
    respond: () => new Response("<html>", { status: 502 }),
    shown: ["返った内容を読めませんでした（HTTP 502）", UNKNOWN],
  },
  {
    id: "MANAGE-CAUSE-08",
    respond: unreachable,
    shown: ["結果が返りませんでした", UNKNOWN],
  },
])(
  "$id MANAGE-STATE-08 表示を閉じずに出し、もう一度押せる",
  async ({ respond, shown }) => {
    const { writes } = serveProcedures(respond);
    const { button, user, router } = await openDialog();

    await user.click(button("消す"));
    const alert = await screen.findByRole("alert");

    for (const text of shown) expect(alert).toHaveTextContent(text);
    expect(queryDialog()).toBeInTheDocument();
    expect(router.history.location.pathname).toBe(detailPath("W"));
    await user.click(button("消す"));
    await settle();
    expect(writes()).toHaveLength(2);
  },
);

it.each(["取りやめる", "Esc"])(
  "MANAGE-STATE-03 MANAGE-SEQ-01 %s なら、呼ばずに閉じる",
  async (how) => {
    const { writes } = serveProcedures(noContent);
    const { button, user } = await openDialog();

    if (how === "Esc") await user.keyboard("{Escape}");
    else await user.click(button("取りやめる"));
    await settle();

    expect(queryDialog()).toBeNull();
    expect(writes()).toHaveLength(0);
  },
);

it("MANAGE-STATE-09 呼んでいる間に離れたら、後で返っても画面を動かさない", async () => {
  const response = deferred();
  serveProcedures(() => response.promise);
  const { button, user, router } = await openDialog();
  await user.click(button("消す"));

  router.history.push("/new");
  await screen.findByRole("heading", { level: 1, name: "手順を作る" });
  response.resolve(noContent());
  await settle();

  expect(router.history.location.pathname).toBe("/new");
});

it("MANAGE-VIEW-01 EDIT-NAV-02 中身を読めたときだけ、直す・名前を直す・消すを置く", async () => {
  const response = deferred();
  mockServer(() => response.promise);
  renderApp(detailPath("W"));
  await screen.findByText("読み込んでいます");
  expect(screen.queryByRole("button", { name: "消す" })).toBeNull();

  response.resolve(problem(404, "procedure_not_found"));
  await screen.findByRole("alert");

  expect(screen.queryByRole("link", { name: "直す" })).toBeNull();
  expect(screen.queryByRole("button", { name: "名前を直す" })).toBeNull();
  expect(screen.queryByRole("button", { name: "消す" })).toBeNull();
});

/** 再生の結果が返らないまま、中身の画面の操作をする */
async function startRun() {
  const run = deferred();
  const { writes } = serveProcedures((call) => {
    if (call.method === "POST") return run.promise;
    return call.method === "DELETE" ? noContent() : saved("W2");
  });
  const view = renderApp(detailPath("W"));
  await view.user.click(
    await screen.findByRole("button", { name: "再生する" }),
  );
  await view.user.click(screen.getByRole("button", { name: "始める" }));
  await screen.findByText("再生しています");
  return { ...view, writes };
}

it("MANAGE-VIEW-07 EDIT-NAV-02 再生を待つ間も、直す画面に移れる", async () => {
  const { user, router } = await startRun();

  await user.click(screen.getByRole("link", { name: "直す" }));

  await screen.findByRole("textbox", { name: "手順の JSON" });
  expect(router.history.location.pathname).toBe(`${detailPath("W")}/edit`);
});

it.each([
  { open: "名前を直す", confirm: "直す", method: "PATCH" },
  { open: "消す", confirm: "消す", method: "DELETE" },
])(
  "MANAGE-VIEW-07 再生を待つ間も、$open ができる",
  async ({ open, confirm, method }) => {
    const { user, writes } = await startRun();

    await user.click(screen.getByRole("button", { name: open }));
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: confirm }));
    await settle();

    expect(writes().map((call) => call.method)).toEqual(["POST", method]);
    expect(screen.queryByText("再生しています")).toBeNull();
  },
);
