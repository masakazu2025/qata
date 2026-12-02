// qata-server のモック。fetch を差し替えて、契約の形の応答を返す
import { vi } from "vitest";

import type { components } from "@/api/schema.gen";

export interface Call {
  method: string;
  url: URL;
  contentType: string | null;
  redirect: RequestRedirect;
  body: string;
}

type Handler = (call: Call) => Response | Promise<Response>;

/** fetch を差し替える。返す配列には、呼ばれたものが順に入る */
export function mockServer(handler: Handler): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const call: Call = {
      method: request.method,
      url: new URL(request.url),
      contentType: request.headers.get("Content-Type"),
      redirect: request.redirect,
      body: await request.text(),
    };
    calls.push(call);
    return handler(call);
  });
  return calls;
}

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function problem(
  status: number,
  code: string,
  detail?: string,
): Response {
  const body: components["schemas"]["problem.schema"] = {
    type: "about:blank",
    title: code,
    status,
    code,
    ...(detail === undefined ? {} : { detail }),
  };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/problem+json" },
  });
}

export function unreachable(): never {
  throw new TypeError("Failed to fetch");
}

/** 後から返す応答。resolve を呼ぶまで返らない */
export function deferred() {
  let resolve: (response: Response) => void = () => undefined;
  const promise = new Promise<Response>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
