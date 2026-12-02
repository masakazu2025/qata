// REST の応答の見分け（docs/design/app-shell.md の APP-RES）

export type Failure =
  | { kind: "problem"; code: string; detail: string | undefined }
  | { kind: "unreadable"; status: number }
  | { kind: "unreachable" };

export class ApiFailure extends Error {
  readonly failure: Failure;

  constructor(failure: Failure) {
    super(failure.kind);
    this.name = "ApiFailure";
    this.failure = failure;
  }
}

/** openapi-fetch を parseAs: "text" で呼んだ結果。2xx の本文は data、ほかは error */
interface RawResult {
  data?: unknown;
  error?: unknown;
  response: Response;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseJson(text: unknown): unknown {
  if (typeof text !== "string") return undefined;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    // JSON でない本文は、形の違う本文と同じく「読めない応答」にする
    return undefined;
  }
}

function failureOfError(error: unknown, status: number): Failure {
  if (isRecord(error) && typeof error.code === "string") {
    const detail = typeof error.detail === "string" ? error.detail : undefined;
    return { kind: "problem", code: error.code, detail };
  }
  return { kind: "unreadable", status };
}

/** 呼んで、成功なら本文を返す。ほかは ApiFailure を投げる */
export async function callApi<T>(
  request: () => Promise<RawResult>,
  isExpected: (body: unknown) => body is T,
): Promise<T> {
  let result: RawResult;
  try {
    result = await request();
  } catch {
    // つながらない・途中で切れた・転送が返った（APP-RES-04）
    throw new ApiFailure({ kind: "unreachable" });
  }
  const { data, error, response } = result;
  if (!response.ok) {
    throw new ApiFailure(failureOfError(error, response.status));
  }
  const body = parseJson(data);
  if (!isExpected(body)) {
    throw new ApiFailure({ kind: "unreadable", status: response.status });
  }
  return body;
}
