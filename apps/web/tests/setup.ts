import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

// jsdom にはスクロールがない（TanStack Router が画面を移るときに呼ぶ）
if (typeof window !== "undefined") {
  window.scrollTo = () => undefined;
}
