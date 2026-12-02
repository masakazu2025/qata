// 作る画面（docs/design/procedure-edit.md）
import { readFileSync } from "node:fs";

import { fireEvent, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { deferred, problem, unreachable } from "../../support/mockServer";
import { saved, serveProcedures, settle } from "../../support/procedureServer";
import { renderApp } from "../../support/renderApp";

const editor = () =>
  screen.findByRole<HTMLTextAreaElement>("textbox", { name: "手順の JSON" });
const saveButton = () => screen.getByRole("button", { name: "保存する" });
const cancelButton = () => screen.getByRole("button", { name: "取りやめる" });

async function openWith(text: string) {
  const view = renderApp("/new");
  fireEvent.change(await editor(), { target: { value: text } });
  return view;
}

it("EDIT-VIEW-01 入力欄・保存・取りやめるを出し、開いただけでは呼ばない", async () => {
  const { calls } = serveProcedures(() => saved("a", 201));
  renderApp("/new");

  expect(await editor()).toBeEnabled();
  expect(saveButton()).toBeEnabled();
  expect(cancelButton()).toBeEnabled();
  expect(calls).toHaveLength(0);
});

it("EDIT-VIEW-02 ひな形は、名前が空の字下げした手順の JSON", async () => {
  serveProcedures(() => saved("a", 201));
  renderApp("/new");

  const { value } = await editor();

  expect(value).toContain('\n  "name": ""');
  expect(JSON.parse(value)).toEqual({
    name: "",
    description: "",
    operations: [{ operation: "wait", arguments: { milliseconds: 1000 } }],
  });
});

/** 契約から読む。説明が、今の契約の操作と引数とキーの名前を落としていないかを確かめる */
function contract(file: string): unknown {
  return JSON.parse(
    readFileSync(`../../contracts/schemas/${file}`, "utf8"),
  ) as unknown;
}

interface OperationShape {
  properties: {
    operation: { const: string };
    arguments: { properties: Record<string, unknown> };
  };
}

it("EDIT-VIEW-03 書ける操作・引数・キーの名前・参照の書き方を読める", async () => {
  const procedure = contract("procedure.schema.json") as {
    properties: { operations: { items: { oneOf: OperationShape[] } } };
  };
  const keys = contract("key-name.schema.json") as { enum: string[] };
  serveProcedures(() => saved("a", 201));
  renderApp("/new");
  await editor();

  const help = screen.getByRole("region", { name: "手順の書き方" });

  for (const { properties } of procedure.properties.operations.items.oneOf) {
    expect(help).toHaveTextContent(properties.operation.const);
    for (const argument of Object.keys(properties.arguments.properties)) {
      expect(help).toHaveTextContent(argument);
    }
  }
  for (const key of keys.enum) expect(help).toHaveTextContent(key);
  expect(help).toHaveTextContent('{"parameter": "名前"}');
});

interface Limits {
  minLength: number;
  maxLength: number;
  minItems: number;
  maxItems: number;
  minimum: number;
  maximum: number;
  pattern: string;
}

/** 契約の中の、道筋で指した場所の上限 */
function limits(file: string, ...path: (string | number)[]): Limits {
  let at = contract(file) as Record<string | number, unknown>;
  for (const key of path) at = at[key] as Record<string | number, unknown>;
  return at as unknown as Limits;
}

it("EDIT-VIEW-03 上限の数は、今の契約と同じ", async () => {
  const of = (...path: (string | number)[]) =>
    limits("procedure.schema.json", ...path);
  const name = of("properties", "name");
  const parameters = of("properties", "parameters");
  const operations = of("properties", "operations");
  // 操作の並びの 4 番目が wait
  const wait = of(
    ...["properties", "operations", "items", "oneOf", 3, "properties"],
    ...["arguments", "properties", "milliseconds", "oneOf", 0],
  );
  const description = of("properties", "description");
  const parameterDescription = of(
    ...["properties", "parameters", "items", "properties", "description"],
  );
  const value = of("$defs", "values", "additionalProperties", "oneOf", 0);
  const x = limits("screen-position.schema.json", "properties", "x");
  serveProcedures(() => saved("a", 201));
  renderApp("/new");
  await editor();

  const help = screen.getByRole("region", { name: "手順の書き方" });

  for (const text of [
    `${String(name.minLength)}〜${String(name.maxLength)} 文字`,
    `説明。${String(description.maxLength)} 文字まで`,
    `${String(parameters.minItems)}〜${String(parameters.maxItems)} 個`,
    of("$defs", "parameterName").pattern,
    `任意で ${String(parameterDescription.maxLength)} 文字まで`,
    `${String(operations.minItems)}〜${String(operations.maxItems)} 個`,
    `${String(x.minimum)} 以上の整数`,
    `${String(wait.minimum)}〜${String(wait.maximum)}`,
    `値は ${String(value.maxLength)} 文字まで`,
  ]) {
    expect(help).toHaveTextContent(text);
  }
});

it.each([
  { label: "JSON", text: '{"name": "S1", "operations": []}' },
  { label: "JSON でない文字", text: "{" },
  { label: "空", text: "" },
  { label: "前後の空白と知らない欄", text: '  {"extra": 1,\n "name":"a"}  \n' },
])(
  "EDIT-SEQ-02 EDIT-BODY-01 EDIT-BODY-03 $label もそのまま本文にして送る",
  async ({ text }) => {
    const { writes } = serveProcedures(() => problem(400, "invalid_arguments"));
    const { user } = await openWith(text);

    await user.click(saveButton());
    await screen.findByRole("alert");

    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({
      method: "POST",
      contentType: "application/json",
      body: text,
    });
    expect(writes()[0]?.url.pathname).toBe("/api/procedures");
  },
);

it("EDIT-VIEW-05 EDIT-STATE-01 EDIT-STATE-05 EDIT-STATE-06 EDIT-STATE-07 保存中は押せず、二度押しでも一回だけ呼ぶ", async () => {
  const response = deferred();
  const { writes } = serveProcedures(() => response.promise);
  await openWith("{}");

  // 表示が変わる前の二度押し
  const button = saveButton();
  fireEvent.click(button);
  fireEvent.click(button);

  expect(await screen.findByText("保存しています")).toBeInTheDocument();
  expect(saveButton()).toBeDisabled();
  expect(cancelButton()).toBeDisabled();
  expect(await editor()).toBeDisabled();
  await settle();
  expect(writes()).toHaveLength(1);
});

it.each([
  {
    id: "EDIT-NAV-03 EDIT-SEQ-03 EDIT-STATE-08",
    name: "メモ帳 #1 ?50%",
    pathname: `/procedures/${encodeURIComponent("メモ帳 #1 ?50%")}`,
  },
  { id: "EDIT-NAV-04", name: ".", pathname: "/" },
  { id: "EDIT-NAV-04", name: "..", pathname: "/" },
])(
  "$id 作れたら、返った名前 $name に合わせて移る",
  async ({ name, pathname }) => {
    serveProcedures(() => saved(name, 201));
    const { user, router } = await openWith("{}");

    await user.click(saveButton());

    const heading = pathname === "/" ? "手順の一覧" : name;
    expect(
      await screen.findByRole("heading", { level: 1, name: heading }),
    ).toBeInTheDocument();
    expect(router.history.location.pathname).toBe(pathname);
  },
);

it("EDIT-NAV-08 作れた後に戻っても、作る画面には戻らない", async () => {
  serveProcedures(() => saved("S1", 201));
  const { user, router } = renderApp("/");
  await user.click(await screen.findByRole("link", { name: "手順を作る" }));
  await user.click(await screen.findByRole("button", { name: "保存する" }));
  await screen.findByRole("heading", { level: 1, name: "S1" });

  router.history.back();

  expect(
    await screen.findByRole("heading", { level: 1, name: "手順の一覧" }),
  ).toBeInTheDocument();
});

const UNKNOWN = "保存されたかどうか分かりません。一覧で確かめてください。";

it.each([
  {
    id: "EDIT-CAUSE-01 EDIT-SEQ-04",
    respond: () => problem(400, "invalid_arguments", "1 番目の操作"),
    shown: ["保存は断られました", "invalid_arguments", "1 番目の操作"],
  },
  {
    id: "EDIT-CAUSE-02",
    respond: () => problem(409, "procedure_already_exists"),
    shown: ["保存は断られました", "procedure_already_exists"],
  },
  ...[
    "procedure_not_found",
    "procedure_call_cycle",
    "procedure_too_large",
    "procedure_values_mismatch",
  ].map((code) => ({
    id: `EDIT-CAUSE-03 ${code}`,
    respond: () => problem(422, code),
    shown: ["保存は断られました", code],
  })),
  {
    id: "EDIT-CAUSE-05",
    respond: () => problem(500, "internal_error"),
    shown: ["保存は断られました", "internal_error"],
  },
  {
    id: "EDIT-CAUSE-06 Problem でないエラー",
    respond: () => new Response("<html>", { status: 502 }),
    shown: ["返った内容を読めませんでした（HTTP 502）", UNKNOWN],
  },
  {
    id: "EDIT-CAUSE-06 name のない 201",
    respond: () => new Response("{}", { status: 201 }),
    shown: ["返った内容を読めませんでした（HTTP 201）", UNKNOWN],
  },
  {
    id: "EDIT-CAUSE-07",
    respond: unreachable,
    shown: ["結果が返りませんでした", UNKNOWN],
  },
])(
  "$id EDIT-STATE-09 文字を残して出し、もう一度保存できる",
  async ({ respond, shown }) => {
    const { writes } = serveProcedures(respond);
    const { user, router } = await openWith("{ 書きかけ");

    await user.click(saveButton());
    const alert = await screen.findByRole("alert");

    for (const text of shown) expect(alert).toHaveTextContent(text);
    expect(await editor()).toHaveValue("{ 書きかけ");
    expect(await editor()).toBeEnabled();
    expect(router.history.location.pathname).toBe("/new");
    expect(writes()).toHaveLength(1);

    await user.click(saveButton());
    await settle();
    expect(writes()).toHaveLength(2);
  },
);

it("EDIT-STATE-01 EDIT-STATE-03 失敗の表示は、書き換えても残り、次の保存で消える", async () => {
  const second = deferred();
  const { writes } = serveProcedures(() =>
    writes().length === 1 ? problem(400, "invalid_arguments") : second.promise,
  );
  const { user } = await openWith("{");
  await user.click(saveButton());
  await screen.findByRole("alert");

  await user.type(await editor(), "x");
  expect(screen.getByRole("alert")).toBeInTheDocument();

  await user.click(saveButton());
  expect(await screen.findByText("保存しています")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).toBeNull();
});

it("EDIT-NAV-06 EDIT-STATE-02 取りやめると、呼ばずに一覧に移る", async () => {
  const { writes } = serveProcedures(() => saved("a", 201));
  const { user, router } = await openWith('{"name": "a"}');

  await user.click(cancelButton());

  await screen.findByRole("heading", { level: 1, name: "手順の一覧" });
  expect(router.history.location.pathname).toBe("/");
  expect(writes()).toHaveLength(0);
});

it("EDIT-STATE-04 確かめずに移れて、開き直すとひな形から", async () => {
  const { writes } = serveProcedures(() => saved("a", 201));
  const { router } = await openWith("書きかけ");

  router.history.push("/");
  await screen.findByRole("heading", { level: 1, name: "手順の一覧" });
  router.history.push("/new");

  expect((await editor()).value).toContain('"operations"');
  expect(writes()).toHaveLength(0);
});

it("EDIT-STATE-10 保存中に離れたら、後で返っても画面を動かさない", async () => {
  const response = deferred();
  serveProcedures(() => response.promise);
  const { user, router } = await openWith("{}");
  await user.click(saveButton());

  router.history.push("/procedures/other");
  await screen.findByRole("heading", { level: 1, name: "other" });
  response.resolve(saved("S1", 201));
  await settle();

  expect(router.history.location.pathname).toBe("/procedures/other");
});
