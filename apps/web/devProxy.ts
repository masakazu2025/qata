// 開発のとき（npm run dev）だけの、qata-server への中継（docs/design/app-shell.md の APP-DEV）
import type { ProxyOptions } from "vite";

const DEFAULT_PORT = 8100;

export function readServerPort(value: string | undefined): number {
  if (value === undefined || value === "") return DEFAULT_PORT;
  const port = /^[0-9]{1,5}$/.test(value) ? Number(value) : 0;
  if (port < 1 || port > 65535) {
    // 入れた値は文に載せない
    throw new Error("QATA_SERVER_PORT は 1〜65535 の数字にする");
  }
  return port;
}

/**
 * 中継で付け替える Origin。開発サーバー自身のページからの呼び出しだけを付け替え、
 * ほかは undefined（そのまま送り、qata-server に断らせる）
 */
export function rewrittenOrigin(
  origin: string | undefined,
  host: string | undefined,
  target: string,
): string | undefined {
  if (origin === undefined || host === undefined) return undefined;
  return origin === `http://${host}` ? target : undefined;
}

export function apiProxy(port: number): ProxyOptions {
  const target = `http://127.0.0.1:${String(port)}`;
  return {
    target,
    changeOrigin: true,
    configure: (proxy) => {
      proxy.on("proxyReq", (proxyRequest, request) => {
        const { origin, host } = request.headers;
        const rewritten = rewrittenOrigin(origin, host, target);
        if (rewritten !== undefined) {
          proxyRequest.setHeader("origin", rewritten);
        }
      });
    },
  };
}
