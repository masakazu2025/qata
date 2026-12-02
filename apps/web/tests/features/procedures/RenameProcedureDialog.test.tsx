// 名前を直す（docs/design/procedure-rename-delete.md）
import { fireEvent, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";

import { deferred, problem, unreachable } from "../../support/mockServer";
import { saved, serveProcedures, settle } from "../../support/procedureServer";
import { detailPath, renderApp } from "../../support/renderApp";

const NAME = "メモ帳 #1 ?50%";

async function openDialog(name = "W") {
  const view = renderApp(detailPath(name));
  await view.user.click(
    await screen.findByRole("button", { name: "名前を直す" }),
  );
  const dialog = await screen.findByRole("alertdialog");
  const input = within(dialog).getByRole("textbox", { name: "新しい名前" });
  const button = (label: string) =>
    within(dialog).getByRole("button", { name: label });
  return { ...view, dialog, input, button };
}

const queryDialog = () => screen.queryByRole("alertdialog");

it("MANAGE-VIEW-02 MANAGE-STATE-01 今の名前の入った欄と、直す・取りやめるを出し、呼ばない", async () => {
  const { writes } = serveProcedures(() => saved("a"));
  const { input, button } = await openDialog(NAME);

  expect(input).toHaveValue(NAME);
  expect(button("直す")).toBeEnabled();
  expect(button("取りやめる")).toBeEnabled();
  expect(writes()).toHaveLength(0);
});

it.each([
  { how: "直すボタン", text: "S1 改" },
  { how: "Enter", text: "a/b" },
  { how: "直すボタン", text: "" },
])(
  "MANAGE-BODY-01 MANAGE-SEQ-02 $how で「$text」を確かめずに PATCH する",
  async ({ how, text }) => {
    const { writes } = serveProcedures(() => problem(400, "invalid_arguments"));
    const { input, button, user } = await openDialog(NAME);
    await user.clear(input);
    if (text !== "") await user.type(input, text);

    if (how === "Enter") await user.type(input, "{Enter}");
    else await user.click(button("直す"));
    await screen.findByText("invalid_arguments");

    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({
      method: "PATCH",
      contentType: "application/json",
      body: JSON.stringify({ name: text }),
    });
    expect(writes()[0]?.url.pathname).toBe(
      `/api/procedures/${encodeURIComponent(NAME)}`,
    );
  },
);

it("MANAGE-VIEW-05 MANAGE-STATE-02 MANAGE-STATE-05 MANAGE-STATE-06 呼んでいる間は押せず閉じず、一回だけ呼ぶ", async () => {
  const response = deferred();
  const { writes } = serveProcedures(() => response.promise);
  const { input, button, user } = await openDialog();

  // 表示が変わる前の二度押し
  const submit = button("直す");
  fireEvent.click(submit);
  fireEvent.click(submit);

  expect(await screen.findByText("名前を直しています")).toBeInTheDocument();
  expect(button("直す")).toBeDisabled();
  expect(button("取りやめる")).toBeDisabled();
  expect(input).toBeDisabled();
  await user.keyboard("{Escape}");
  expect(queryDialog()).toBeInTheDocument();
  await settle();
  expect(writes()).toHaveLength(1);
});

it.each([
  {
    id: "MANAGE-NAME-01 MANAGE-STATE-07",
    next: "S1 改",
    pathname: detailPath("S1 改"),
    heading: "S1 改",
  },
  { id: "MANAGE-NAME-02", next: ".", pathname: "/", heading: "手順の一覧" },
  { id: "MANAGE-NAME-02", next: "..", pathname: "/", heading: "手順の一覧" },
  {
    id: "MANAGE-NAME-03",
    next: "W",
    pathname: detailPath("W"),
    heading: "W",
  },
])(
  "$id 直せたら、返った名前 $next に合わせて移る",
  async ({ next, pathname, heading }) => {
    serveProcedures(() => saved(next));
    const { button, user, router } = await openDialog();

    await user.click(button("直す"));

    expect(
      await screen.findByRole("heading", { level: 1, name: heading }),
    ).toBeInTheDocument();
    await settle();
    expect(queryDialog()).toBeNull();
    expect(router.history.location.pathname).toBe(pathname);
  },
);

it("MANAGE-NAME-05 直せた後に戻っても、元の名前の画面には戻らない", async () => {
  serveProcedures(() => saved("W2"));
  const { user, router } = renderApp("/");
  await screen.findByText("保存した手順がありません。");
  router.history.push(detailPath("W"));
  await user.click(await screen.findByRole("button", { name: "名前を直す" }));
  await user.click(await screen.findByRole("button", { name: "直す" }));
  await screen.findByRole("heading", { level: 1, name: "W2" });

  router.history.back();

  expect(
    await screen.findByRole("heading", { level: 1, name: "手順の一覧" }),
  ).toBeInTheDocument();
});

const UNKNOWN = "直されたかどうか分かりません。";

it.each([
  {
    id: "MANAGE-CAUSE-01 MANAGE-SEQ-04",
    respond: () => problem(409, "procedure_already_exists", "C はあります"),
    shown: [
      "名前を直すのは断られました",
      "procedure_already_exists",
      "C はあります",
    ],
  },
  {
    id: "MANAGE-CAUSE-02",
    respond: () => problem(404, "procedure_not_found"),
    shown: ["名前を直すのは断られました", "procedure_not_found"],
  },
  {
    id: "MANAGE-CAUSE-03",
    respond: () => new Response("{}"),
    shown: ["返った内容を読めませんでした（HTTP 200）", UNKNOWN],
  },
  {
    id: "MANAGE-CAUSE-04",
    respond: unreachable,
    shown: ["結果が返りませんでした", UNKNOWN],
  },
])(
  "$id MANAGE-STATE-08 表示を閉じずに出し、もう一度押せる",
  async ({ respond, shown }) => {
    const { writes } = serveProcedures(respond);
    const { button, user, router } = await openDialog();

    await user.click(button("直す"));
    const alert = await screen.findByRole("alert");

    for (const text of shown) expect(alert).toHaveTextContent(text);
    expect(queryDialog()).toBeInTheDocument();
    expect(router.history.location.pathname).toBe(detailPath("W"));
    await user.click(button("直す"));
    await settle();
    expect(writes()).toHaveLength(2);
  },
);

it.each(["取りやめる", "Esc"])(
  "MANAGE-STATE-03 MANAGE-STATE-10 MANAGE-SEQ-01 %s なら呼ばずに閉じ、開き直すと初めから",
  async (how) => {
    const { writes } = serveProcedures(() => problem(409, "x_refused"));
    const { input, button, user } = await openDialog();
    await user.type(input, "2");
    await user.click(button("直す"));
    await screen.findByRole("alert");

    if (how === "Esc") await user.keyboard("{Escape}");
    else await user.click(button("取りやめる"));

    expect(queryDialog()).toBeNull();
    expect(writes()).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "名前を直す" }));
    expect(screen.getByRole("textbox", { name: "新しい名前" })).toHaveValue(
      "W",
    );
    expect(screen.queryByRole("alert")).toBeNull();
  },
);

it("MANAGE-STATE-04 呼ぶ前に離れると、閉じて呼ばない", async () => {
  const { writes } = serveProcedures(() => saved("a"));
  const { router } = await openDialog();

  router.history.push(detailPath("other"));
  await screen.findByRole("heading", { level: 1, name: "other" });

  expect(queryDialog()).toBeNull();
  expect(writes()).toHaveLength(0);
});

it("MANAGE-STATE-09 呼んでいる間に離れたら、後で返っても画面を動かさない", async () => {
  const response = deferred();
  serveProcedures(() => response.promise);
  const { button, user, router } = await openDialog();
  await user.click(button("直す"));

  router.history.push("/new");
  await screen.findByRole("heading", { level: 1, name: "手順を作る" });
  response.resolve(saved("W2"));
  await settle();

  expect(router.history.location.pathname).toBe("/new");
});
