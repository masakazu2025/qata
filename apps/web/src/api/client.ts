import createClient from "openapi-fetch";

import type { paths } from "./schema.gen";

// qata-server の REST のクライアント。画面を配ったオリジンの /api/ を呼ぶ（APP-ORIGIN-01）。
// 型は契約（contracts/qata-server/openapi.yaml）から作った schema.gen.ts
export const apiClient = createClient<paths>({
  baseUrl: window.location.origin,
  // 転送は追わない。リクエストを、配られたオリジンの外に送らない（APP-ORIGIN-03）
  redirect: "error",
  // fetch は呼ぶたびに引く（テストで差し替えられるように）
  fetch: (request) => globalThis.fetch(request),
});
