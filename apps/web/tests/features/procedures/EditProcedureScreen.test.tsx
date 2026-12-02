// 直す画面（docs/design/procedure-edit.md）
import { fireEvent, screen } from "@testing-library/react";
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
const editPath = (name: string) => `${detailPath(name)}/edit`;
const editor = () =>
  screen.findByRole<HTMLTextAreaElement>("textbox", { name: "手順の JSON" });
const saveButton = () => screen.getByRole("button", { name: "保存する" });

it("EDIT-SEQ-01 EDIT-LOAD-02 読んだ手順の JSON を、字下げして入れる", async () => {
  // 値に直すと丸まる大きな整数と、欄の並び
  const body =
    '{"name":"C","operations":[{"operation":"call_procedure","arguments":{"name":"W","values":{"ms":9007199254740993}}}]}';
  const calls = mockServer(() => new Response(body));
  renderApp(editPath("C"));

  const { value } = await editor();

  expect(value).toContain('{\n  "name": "C",\n  "operations": [\n    {');
  expect(value).toContain('"ms": 9007199254740993');
  expect(value.replace(/\s/g, "")).toBe(body);
  expect(calls.map((call) => [call.method, call.url.pathname])).toEqual([
    ["GET", "/api/procedures/C"],
  ]);
});

it("EDIT-VIEW-04 EDIT-VIEW-03 名前はここでは直せないことと、書き方を出す", async () => {
  serveProcedures(() => saved("W"));
  renderApp(editPath("W"));
  await editor();

  expect(await editor()).toHaveAccessibleDescription(
    /名前はここでは直せません.*名前を直す/,
  );
  expect(
    screen.getByRole("region", { name: "手順の書き方" }),
  ).toBeInTheDocument();
});

it("EDIT-LOAD-01 読み込み中は、入力欄と保存を出さない", async () => {
  mockServer(() => deferred().promise);
  renderApp(editPath("W"));

  expect(await screen.findByText("読み込んでいます")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button", { name: "保存する" })).toBeNull();
});

it("EDIT-LOAD-03 手順がなければ、ないことと一覧に戻るリンク", async () => {
  mockServer(() => problem(404, "procedure_not_found"));
  renderApp(editPath("NoSuch"));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "この名前の手順はありません。",
  );
  expect(screen.getByRole("link", { name: "一覧に戻る" })).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it.each([
  {
    label: "Problem",
    respond: () => problem(500, "internal_error"),
    shown: "internal_error",
  },
  {
    label: "読めない応答",
    respond: () => new Response('{"name":"W"}'),
    shown: "返った内容を読めませんでした（HTTP 200）",
  },
  {
    label: "返らない",
    respond: unreachable,
    shown: "qata-server につながりません",
  },
])(
  "EDIT-LOAD-04 $label なら、原因と読み直すを出す",
  async ({ respond, shown }) => {
    const calls = mockServer(respond);
    const { user } = renderApp(editPath("W"));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("手順を読めませんでした");
    expect(alert).toHaveTextContent(shown);

    await user.click(screen.getByRole("button", { name: "読み直す" }));
    await settle();
    expect(calls).toHaveLength(2);
  },
);

it("EDIT-LOAD-05 開き直すと、読み直した中身で、書きかけは残らない", async () => {
  let reads = 0;
  mockServer(() => {
    reads += 1;
    return json({
      name: "W",
      description: `${String(reads)}回目`,
      operations: [],
    });
  });
  const { router } = renderApp(editPath("W"));
  fireEvent.change(await editor(), { target: { value: "書きかけ" } });

  router.history.push("/new");
  await screen.findByRole("heading", { level: 1, name: "手順を作る" });
  router.history.back();
  await screen.findByRole("heading", { level: 1, name: "手順を直す" });

  expect((await editor()).value).toContain("2回目");
});

it.each([".", "..", "%2E%2E"])(
  "EDIT-LOAD-06 名前が %s の直す画面は、開けないと出し、呼ばない",
  async (segment) => {
    const calls = mockServer(() => saved("a"));
    renderApp(`/procedures/${segment}/edit`);

    expect(
      await screen.findByRole("link", { name: "一覧に戻る" }),
    ).toBeInTheDocument();
    await settle();
    expect(calls).toHaveLength(0);
  },
);

it.each([NAME, "new", "edit"])(
  "EDIT-BODY-02 EDIT-NAV-05 EDIT-SEQ-02 %s を PUT し、中身を読み直して出す",
  async (name) => {
    const { calls, writes } = serveProcedures(() => saved(name));
    const { user, router } = renderApp(editPath(name));
    // 本文の name を書き換えても、パスは開いた手順のまま
    fireEvent.change(await editor(), { target: { value: '{"name":"W2"}' } });

    await user.click(saveButton());
    await screen.findByRole("list", { name: "操作" });

    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({
      method: "PUT",
      contentType: "application/json",
      body: '{"name":"W2"}',
    });
    const path = `/api/procedures/${encodeURIComponent(name)}`;
    expect(writes()[0]?.url.pathname).toBe(path);
    expect(router.history.location.pathname).toBe(detailPath(name));
    // 直す画面で読んだ後、中身の画面でもう一度読む
    expect(calls.map((call) => [call.method, call.url.pathname])).toEqual([
      ["GET", path],
      ["PUT", path],
      ["GET", path],
    ]);
  },
);

it("EDIT-NAV-08 直せた後に戻っても、直す画面には戻らない", async () => {
  serveProcedures(() => saved("W"));
  const { user, router } = renderApp("/");
  await screen.findByText("保存した手順がありません。");
  router.history.push(editPath("W"));
  await editor();
  await user.click(saveButton());
  await screen.findByRole("list", { name: "操作" });

  router.history.back();

  expect(
    await screen.findByRole("heading", { level: 1, name: "手順の一覧" }),
  ).toBeInTheDocument();
});

const UNKNOWN = "直されたかどうか分かりません。";

it.each([
  {
    id: "EDIT-CAUSE-01",
    respond: () => problem(400, "invalid_arguments", "名前は直せません"),
    shown: ["保存は断られました", "invalid_arguments", "名前は直せません"],
  },
  {
    id: "EDIT-CAUSE-04",
    respond: () => problem(404, "procedure_not_found"),
    shown: ["保存は断られました", "procedure_not_found"],
  },
  {
    id: "EDIT-CAUSE-06",
    respond: () => new Response("ok"),
    shown: ["返った内容を読めませんでした（HTTP 200）", UNKNOWN],
  },
  {
    id: "EDIT-CAUSE-08",
    respond: unreachable,
    shown: ["結果が返りませんでした", UNKNOWN],
  },
])("$id EDIT-STATE-09 文字を残して出す", async ({ respond, shown }) => {
  serveProcedures(respond);
  const { user, router } = renderApp(editPath("W"));
  fireEvent.change(await editor(), { target: { value: "{ 書きかけ" } });

  await user.click(saveButton());
  const alert = await screen.findByRole("alert");

  for (const text of shown) expect(alert).toHaveTextContent(text);
  expect(await editor()).toHaveValue("{ 書きかけ");
  expect(router.history.location.pathname).toBe(editPath("W"));
});

it("EDIT-NAV-07 EDIT-STATE-02 取りやめると、保存せずに中身の画面に移る", async () => {
  const { writes } = serveProcedures(() => saved("W"));
  const { user, router } = renderApp(editPath("W"));
  await editor();

  await user.click(screen.getByRole("button", { name: "取りやめる" }));
  await screen.findByRole("list", { name: "操作" });

  expect(router.history.location.pathname).toBe(detailPath("W"));
  expect(writes()).toHaveLength(0);
});

it("EDIT-STATE-10 保存中に離れたら、後で返っても画面を動かさない", async () => {
  const response = deferred();
  serveProcedures(() => response.promise);
  const { user, router } = renderApp(editPath("W"));
  await editor();
  await user.click(saveButton());

  router.history.push("/new");
  await screen.findByRole("heading", { level: 1, name: "手順を作る" });
  response.resolve(saved("W"));
  await settle();

  expect(router.history.location.pathname).toBe("/new");
});
