// 呼び先と、応答の見分け（docs/spec/web/open.md、docs/design/app-shell.md の APP-RES）
import { expect, it } from "vitest";

import { apiClient } from "@/api/client";
import { ApiFailure, callApi } from "@/features/procedures/apiResult";
import { isProcedureList } from "@/features/procedures/shapes";

import { json, mockServer, problem, unreachable } from "../support/mockServer";

const list = () =>
  callApi(
    () => apiClient.GET("/api/procedures", { parseAs: "text" }),
    isProcedureList,
  );

async function failureOf(promise: Promise<unknown>) {
  const error = await promise.then(
    () => undefined,
    (reason: unknown) => reason,
  );
  return error instanceof ApiFailure ? error.failure : error;
}

// 呼び先
it("ページのオリジンの /api/ を呼び、転送は追わない", async () => {
  const calls = mockServer(() => json({ procedures: [] }));

  await list();

  expect(calls[0]?.url.href).toBe(`${window.location.origin}/api/procedures`);
  expect(calls[0]?.redirect).toBe("error");
});

// 応答の見分け
it("APP-RES-01 契約の形の本文は成功", async () => {
  mockServer(() => json({ procedures: [] }));

  await expect(list()).resolves.toEqual({ procedures: [] });
});

it.each([{ detail: "断りました" }, { detail: undefined }])(
  "APP-RES-02 Problem は code と説明（$detail）",
  async ({ detail }) => {
    mockServer(() => problem(403, "client_not_allowed", detail));

    expect(await failureOf(list())).toEqual({
      kind: "problem",
      code: "client_not_allowed",
      detail,
    });
  },
);

it.each([
  { id: "APP-RES-03", label: "HTML のエラー", status: 502, body: "<html>" },
  { id: "APP-RES-03", label: "空のエラー", status: 500, body: "" },
  {
    id: "APP-RES-03",
    label: "code のないエラー",
    status: 400,
    body: '{"detail":"x"}',
  },
  { id: "APP-RES-06", label: "JSON でない成功", status: 200, body: "<html>" },
  { id: "APP-RES-06", label: "空の成功", status: 200, body: "" },
  { id: "APP-RES-06", label: "欄の足りない成功", status: 200, body: "{}" },
  {
    id: "APP-RES-06",
    label: "欄の型が違う成功",
    status: 200,
    body: '{"procedures":[1]}',
  },
])("$id $label は読めない応答", async ({ status, body }) => {
  mockServer(() => new Response(body, { status }));

  expect(await failureOf(list())).toEqual({ kind: "unreadable", status });
});

it("APP-RES-04 呼べなければ、返らなかった", async () => {
  mockServer(unreachable);

  expect(await failureOf(list())).toEqual({ kind: "unreachable" });
});

it("APP-RES-04 本文の途中で切れても、返らなかった", async () => {
  const broken = new ReadableStream({
    start(controller) {
      controller.error(new TypeError("terminated"));
    },
  });
  mockServer(() => new Response(broken, { status: 200 }));

  expect(await failureOf(list())).toEqual({ kind: "unreachable" });
});
