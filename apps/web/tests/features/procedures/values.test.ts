// 入力欄の値の範囲（docs/design/procedure-run.md の RUN-INPUT）
import { expect, it } from "vitest";

import type { Parameter } from "@/features/procedures/types";
import { readValues } from "@/features/procedures/values";

function read(type: "string" | "integer", text: string) {
  const parameters: Parameter[] = [{ name: "p", type }];
  const result = readValues(parameters, new Map([["p", text]]));
  return result.isValid ? result.values?.p : result.errors.get("p");
}

const NOT_INTEGER = "整数でありません（半角の数字。前に - を付けられます）";
const OUT_OF_RANGE =
  "-9007199254740991 から 9007199254740991 までの整数を入れてください";

// 入力欄の値
it.each([
  { label: "空", text: "" },
  { label: "500 文字", text: "a".repeat(500) },
  { label: "絵文字 500 文字", text: "😀".repeat(500) },
  { label: "数字や空白", text: " 007 " },
])("RUN-INPUT-01 string の $label はそのまま送る", ({ text }) => {
  expect(read("string", text)).toBe(text);
});

it.each(["a".repeat(501), "😀".repeat(501)])(
  "RUN-INPUT-02 string の 501 文字は誤り",
  (text) => {
    expect(read("string", text)).toBe("500 文字までです");
  },
);

it.each([
  ["0", 0],
  ["-5", -5],
  ["007", 7],
  ["-0", -0],
  ["9007199254740991", Number.MAX_SAFE_INTEGER],
  ["-9007199254740991", -Number.MAX_SAFE_INTEGER],
])("RUN-INPUT-03 integer の %s は整数で送る", (text, value) => {
  expect(read("integer", text)).toBe(value);
});

it("RUN-INPUT-04 integer の空は誤り", () => {
  expect(read("integer", "")).toBe("整数を入れてください");
});

it.each(["abc", "1.5", "+1", "-", " 1", "1 ", "１２", "1e3", "0x10", "--1"])(
  "RUN-INPUT-05 integer の「%s」は誤り",
  (text) => {
    expect(read("integer", text)).toBe(NOT_INTEGER);
  },
);

it.each(["9007199254740992", "-9007199254740992", "9".repeat(400)])(
  "RUN-INPUT-06 integer の範囲の外 %s は誤り",
  (text) => {
    expect(read("integer", text)).toBe(OUT_OF_RANGE);
  },
);

it("RUN-INPUT-07 object の持ち物と同じ名前のパラメータも、ほかと同じに扱う", () => {
  const parameters: Parameter[] = [
    { name: "constructor", type: "string" },
    { name: "valueof", type: "integer" },
  ];

  const empty = readValues(parameters, new Map());
  const filled = readValues(parameters, new Map([["valueof", "2"]]));

  expect(empty.isValid ? [] : [...empty.errors.keys()]).toEqual(["valueof"]);
  expect(filled.isValid && JSON.stringify(filled.values)).toBe(
    '{"constructor":"","valueof":2}',
  );
});

it("RUN-BODY-02 パラメータがなければ、values を作らない", () => {
  expect(readValues([], new Map())).toEqual({
    isValid: true,
    values: undefined,
  });
});
