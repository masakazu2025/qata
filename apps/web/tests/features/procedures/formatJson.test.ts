// 直す画面の字下げ（docs/spec/web/edit.md の「画面の中身」）
import { expect, it } from "vitest";

import { formatJson } from "@/features/procedures/formatJson";

it.each([
  {
    id: "改行のない JSON",
    input: '{"b":1,"a":[{"c":true},null]}',
    output:
      '{\n  "b": 1,\n  "a": [\n    {\n      "c": true\n    },\n    null\n  ]\n}',
  },
  {
    id: "大きな整数と数の書き方",
    input: "[9007199254740993,-12345678901234567890,1.50,1e3]",
    output:
      "[\n  9007199254740993,\n  -12345678901234567890,\n  1.50,\n  1e3\n]",
  },
  {
    id: "文字の中の記号と空白",
    input: String.raw`{"a{}[],: ":"\" } , \\","b":"\u3042  x"}`,
    output: String.raw`{
  "a{}[],: ": "\" } , \\",
  "b": "\u3042  x"
}`,
  },
  {
    id: "空の {} と []",
    input: '{ "a" : { } , "b" : [ ] }',
    output: '{\n  "a": {},\n  "b": []\n}',
  },
])("$id 値に直さずに字下げする", ({ input, output }) => {
  expect(formatJson(input)).toBe(output);
});
