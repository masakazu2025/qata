// 応答の本文に、画面が使う欄があるかの確かめ（docs/design/app-shell.md の「本文が合う」）
import { isRecord } from "./apiResult";
import type {
  Procedure,
  ProcedureList,
  RunResult,
  SavedProcedure,
} from "./types";

function isListOf(
  value: unknown,
  isItem: (item: Record<string, unknown>) => boolean,
): boolean {
  return (
    Array.isArray(value) &&
    value.every((item) => isRecord(item) && isItem(item))
  );
}

export function isProcedureList(body: unknown): body is ProcedureList {
  return (
    isRecord(body) &&
    isListOf(
      body.procedures,
      (item) =>
        typeof item.name === "string" &&
        typeof item.description === "string" &&
        typeof item.operation_count === "number",
    )
  );
}

export function isProcedure(body: unknown): body is Procedure {
  return (
    isRecord(body) &&
    typeof body.name === "string" &&
    (body.parameters === undefined || isListOf(body.parameters, () => true)) &&
    isListOf(
      body.operations,
      (item) => typeof item.operation === "string" && isRecord(item.arguments),
    )
  );
}

/** 作る・直す・名前を直すの応答。画面が使うのは name だけ */
export function isSavedProcedure(body: unknown): body is SavedProcedure {
  return isRecord(body) && typeof body.name === "string";
}

export function isRunResult(body: unknown): body is RunResult {
  if (!isRecord(body) || typeof body.procedure_name !== "string") return false;
  if (body.outcome === "completed") {
    return (
      typeof body.operation_count === "number" &&
      isListOf(body.images, (image) => typeof image.data === "string")
    );
  }
  return (
    body.outcome === "stopped" &&
    typeof body.code === "string" &&
    isListOf(body.stopped_at, () => true)
  );
}
