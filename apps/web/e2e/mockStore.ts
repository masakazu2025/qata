// /api/ を、手順を覚えるモックにする（作る・直す・名前を直す・消すの流れ用。qata-server は立てない）
import type { Page, Route } from "@playwright/test";

export interface Sent {
  method: string;
  path: string;
  contentType: string | undefined;
  body: string;
}

type Store = Map<string, Record<string, unknown>>;

function refuse(route: Route, status: number, code: string) {
  return route.fulfill({
    status,
    contentType: "application/problem+json",
    body: JSON.stringify({ type: "about:blank", title: code, status, code }),
  });
}

function summary(route: Route, name: string, status = 200) {
  return route.fulfill({
    status,
    json: { name, description: "", operation_count: 1 },
  });
}

function create(route: Route, store: Store) {
  const body = route.request().postDataJSON() as { name: string };
  if (store.has(body.name)) {
    return refuse(route, 409, "procedure_already_exists");
  }
  store.set(body.name, body);
  return summary(route, body.name, 201);
}

function answerOne(route: Route, store: Store, name: string) {
  const request = route.request();
  const found = store.get(name);
  if (found === undefined) return refuse(route, 404, "procedure_not_found");
  if (request.method() === "GET") return route.fulfill({ json: found });
  if (request.method() === "DELETE") {
    store.delete(name);
    return route.fulfill({ status: 204 });
  }
  const body = request.postDataJSON() as { name: string };
  if (request.method() === "PUT") {
    store.set(name, body);
  } else {
    store.delete(name);
    store.set(body.name, { ...found, name: body.name });
  }
  return summary(route, body.name);
}

/** 返す配列には、GET でない呼び出しが順に入る */
export async function mockStore(
  page: Page,
  names: string[] = [],
): Promise<Sent[]> {
  const store: Store = new Map(
    names.map((name) => [
      name,
      { name, operations: [{ operation: "take_screenshot", arguments: {} }] },
    ]),
  );
  const sent: Sent[] = [];
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (request.method() !== "GET") {
      sent.push({
        method: request.method(),
        path,
        contentType: request.headers()["content-type"],
        body: request.postData() ?? "",
      });
    }
    if (path !== "/api/procedures") {
      const name = decodeURIComponent(path.slice("/api/procedures/".length));
      await answerOne(route, store, name);
    } else if (request.method() === "POST") {
      await create(route, store);
    } else {
      await route.fulfill({
        json: {
          procedures: [...store.keys()].map((name) => ({
            name,
            description: "",
            operation_count: 1,
          })),
        },
      });
    }
  });
  return sent;
}
