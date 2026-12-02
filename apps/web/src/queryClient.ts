import { QueryClient } from "@tanstack/react-query";

// サーバーのデータの読み方（docs/design/app-shell.md の APP-QUERY）
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // 画面を開くたびに読み、前の中身を残さない
        gcTime: 0,
        // 失敗は呼び直さず、「読み直す」を押してもらう
        retry: false,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        // 同じ端末の qata-server は、ネットワークがなくても呼べる
        networkMode: "always",
      },
      // 再生の結果（画像を含む）は、画面を移ったら捨てる
      mutations: { gcTime: 0, retry: false, networkMode: "always" },
    },
  });
}
