// 画面全体を描く（画面の場所と、サーバーのデータの読み方は、本物を使う）
import {
  createHashHistory,
  createMemoryHistory,
  type RouterHistory,
} from "@tanstack/react-router";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";

import { App } from "@/App";
import { createQueryClient } from "@/queryClient";
import { createAppRouter } from "@/router";

export function renderWithHistory(history: RouterHistory) {
  const router = createAppRouter(history);
  const view = render(
    createElement(App, { router, queryClient: createQueryClient() }),
  );
  return { ...view, router, user: userEvent.setup() };
}

export function renderApp(path = "/") {
  return renderWithHistory(createMemoryHistory({ initialEntries: [path] }));
}

/** ブラウザと同じく、URL の # の後ろから画面を開く */
export function renderAtHash(hash: string) {
  window.history.replaceState(null, "", `/${hash}`);
  return renderWithHistory(createHashHistory());
}

export function detailPath(name: string): string {
  return `/procedures/${encodeURIComponent(name)}`;
}
