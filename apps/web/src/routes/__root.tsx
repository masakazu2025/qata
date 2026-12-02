import { createRootRoute, Link, Outlet } from "@tanstack/react-router";

export const Route = createRootRoute({
  component: Layout,
  notFoundComponent: NotFound,
  errorComponent: ScreenError,
});

function Layout() {
  return (
    <main className="mx-auto max-w-3xl p-4">
      <Outlet />
    </main>
  );
}

function NotFound() {
  return (
    <div className="space-y-3">
      <p>このページはありません。</p>
      <Link to="/">一覧に戻る</Link>
    </div>
  );
}

/** 画面の中の思いがけない例外。例外の中身は出さない */
function ScreenError() {
  return (
    <div role="alert" className="mx-auto max-w-3xl space-y-3 p-4">
      <p>画面でエラーが起きました。</p>
      <Link to="/">一覧に戻る</Link>
    </div>
  );
}
