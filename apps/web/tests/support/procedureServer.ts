// 一覧と中身を返し、作る・直す・名前を直す・消すを、テストごとの応答にするモック
import { type Call, json, mockServer } from "./mockServer";

type Handler = (call: Call) => Response | Promise<Response>;

/** 返す writes() は、GET でない呼び出し */
export function serveProcedures(write: Handler) {
  const calls = mockServer((call) => {
    if (call.method !== "GET") return write(call);
    if (call.url.pathname === "/api/procedures") {
      return json({ procedures: [] });
    }
    const name = decodeURIComponent(
      call.url.pathname.slice("/api/procedures/".length),
    );
    return json({
      name,
      operations: [{ operation: "take_screenshot", arguments: {} }],
    });
  });
  return {
    calls,
    writes: () => calls.filter((call) => call.method !== "GET"),
  };
}

export function saved(name: string, status = 200): Response {
  return json({ name, description: "", operation_count: 1 }, status);
}

/** 返った応答を、画面が受け終わるまで待つ */
export function settle(): Promise<void> {
  return new Promise((done) => setTimeout(done, 30));
}
