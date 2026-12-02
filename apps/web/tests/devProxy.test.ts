// @vitest-environment node
// 開発のときの中継（docs/design/app-shell.md の APP-DEV）。本物の Vite の開発サーバーと、
// qata-server の代わりのサーバーを、空いているポートで立てて確かめる
import { createServer, type IncomingHttpHeaders, request } from "node:http";
import type { AddressInfo } from "node:net";

import { createServer as createViteServer, type ViteDevServer } from "vite";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { apiProxy, readServerPort, rewrittenOrigin } from "../devProxy";

const received: IncomingHttpHeaders[] = [];
const target = createServer((incoming, response) => {
  received.push(incoming.headers);
  response.end("{}");
});
let dev: ViteDevServer;
let devPort = 0;
let targetPort = 0;

beforeAll(async () => {
  await new Promise<void>((done) => target.listen(0, "127.0.0.1", done));
  targetPort = (target.address() as AddressInfo).port;
  dev = await createViteServer({
    configFile: false,
    logLevel: "silent",
    server: {
      host: "127.0.0.1",
      port: 0,
      cors: false,
      proxy: { "/api": apiProxy(targetPort) },
    },
  });
  await dev.listen();
  devPort = (dev.httpServer?.address() as AddressInfo).port;
});

afterAll(async () => {
  await dev.close();
  target.close();
});

/** 開発サーバーに呼び、中継先が受けたヘッダーと、応答のヘッダーを返す */
function send(headers: Record<string, string>, method = "GET") {
  received.length = 0;
  return new Promise<{
    sent: IncomingHttpHeaders | undefined;
    answered: IncomingHttpHeaders;
  }>((done, fail) => {
    const outgoing = request(
      {
        host: "127.0.0.1",
        port: devPort,
        path: "/api/procedures",
        method,
        headers,
      },
      (response) => {
        response.resume();
        response.on("end", () => {
          done({ sent: received[0], answered: response.headers });
        });
      },
    );
    outgoing.on("error", fail);
    outgoing.end();
  });
}

describe("中継で送る Origin", () => {
  it("APP-DEV-01 開発サーバー自身のオリジンは、中継先のオリジンに付け替える", async () => {
    const { sent } = await send({
      origin: `http://127.0.0.1:${String(devPort)}`,
      "sec-fetch-site": "same-origin",
    });

    expect(sent?.origin).toBe(`http://127.0.0.1:${String(targetPort)}`);
    expect(sent?.host).toBe(`127.0.0.1:${String(targetPort)}`);
    expect(sent?.["sec-fetch-site"]).toBe("same-origin");
  });

  it.each(["http://evil.example", "http://127.0.0.1:1", "null"])(
    "APP-DEV-02 ほかの Origin（%s）は付け替えない",
    async (origin) => {
      const { sent } = await send({ origin, "sec-fetch-site": "cross-site" });

      expect(sent?.origin).toBe(origin);
      expect(sent?.["sec-fetch-site"]).toBe("cross-site");
    },
  );

  it("APP-DEV-02 プリフライトに、CORS の許可を返さない", async () => {
    const { answered } = await send(
      {
        origin: "http://localhost:3000",
        "access-control-request-method": "POST",
      },
      "OPTIONS",
    );

    expect(
      Object.keys(answered).filter((name) =>
        name.startsWith("access-control-"),
      ),
    ).toEqual([]);
  });

  it("APP-DEV-03 Origin がなければ、付けない", async () => {
    const { sent } = await send({});

    expect(sent?.origin).toBeUndefined();
    expect(rewrittenOrigin(undefined, "127.0.0.1:5173", "x")).toBeUndefined();
    expect(rewrittenOrigin("http://a", undefined, "x")).toBeUndefined();
  });
});

describe("中継先のポート", () => {
  it.each([undefined, ""])("APP-DEV-04 指定がなければ 8100（%s）", (value) => {
    expect(readServerPort(value)).toBe(8100);
  });

  it.each(["1", "8200", "65535"])("APP-DEV-05 %s はそのポート", (value) => {
    expect(readServerPort(value)).toBe(Number(value));
  });

  it.each(["0", "65536", "abc", "80a", "-1", " 80", "1e3", "100000"])(
    "APP-DEV-06 「%s」は起動せず、入れた値を文に載せない",
    (value) => {
      expect(() => readServerPort(value)).toThrow(
        /^QATA_SERVER_PORT は 1〜65535 の数字にする$/,
      );
    },
  );
});
