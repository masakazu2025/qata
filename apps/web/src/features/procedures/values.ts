// 入力欄の値の確かめ（docs/design/procedure-run.md の RUN-INPUT）
import type { Parameter, RunValues } from "./types";

const STRING_MAX_LENGTH = 500;
const INTEGER = /^-?[0-9]+$/;

type Read = { value: string | number } | { error: string };

function readString(text: string): Read {
  // 文字はコードポイントで数える（qata-server の数え方と同じ）
  if (Array.from(text).length > STRING_MAX_LENGTH) {
    return { error: `${String(STRING_MAX_LENGTH)} 文字までです` };
  }
  return { value: text };
}

function readInteger(text: string): Read {
  if (text === "") return { error: "整数を入れてください" };
  if (!INTEGER.test(text)) {
    return {
      error: "整数でありません（半角の数字。前に - を付けられます）",
    };
  }
  const value = Number(text);
  if (!Number.isSafeInteger(value)) {
    const limit = String(Number.MAX_SAFE_INTEGER);
    return { error: `-${limit} から ${limit} までの整数を入れてください` };
  }
  return { value };
}

export type ReadValues =
  | { isValid: true; values: RunValues | undefined }
  | { isValid: false; errors: ReadonlyMap<string, string> };

/**
 * すべての欄を確かめる。パラメータがなければ values は undefined。
 * パラメータの名前（constructor など）が object の持ち物と重ならないよう、Map で受ける
 */
export function readValues(
  parameters: readonly Parameter[],
  texts: ReadonlyMap<string, string>,
): ReadValues {
  const values = new Map<string, string | number>();
  const errors = new Map<string, string>();
  for (const { name, type } of parameters) {
    const text = texts.get(name) ?? "";
    const read = type === "integer" ? readInteger(text) : readString(text);
    if ("error" in read) errors.set(name, read.error);
    else values.set(name, read.value);
  }
  if (errors.size > 0) return { isValid: false, errors };
  return {
    isValid: true,
    values: parameters.length > 0 ? Object.fromEntries(values) : undefined,
  };
}
