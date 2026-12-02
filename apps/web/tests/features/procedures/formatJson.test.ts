// 直す画面の字下げ（docs/design/procedure-edit.md の「字下げ」）
import { expect, it } from "vitest";

import { formatJson } from "@/features/procedures/formatJson";

it.each([
  {
    id: "EDIT-JSON-01",
    input: '{"b":1,"a":[{"c":true},null]}',
    output:
      '{\n  "b": 1,\n  "a": [\n    {\n      "c": true\n    },\n    null\n  ]\n}',
  },
  {
    id: "EDIT-JSON-02",
    input: "[9007199254740993,-12345678901234567890,1.50,1e3]",
    output:
      "[\n  9007199254740993,\n  -12345678901234567890,\n  1.50,\n  1e3\n]",
  },
  {
    id: "EDIT-JSON-03",
    input: String.raw`{"a{}[],: ":"\" } , \\","b":"\u3042  x"}`,
    output: String.raw`{
  "a{}[],: ": "\" } , \\",
  "b": "\u3042  x"
}`,
  },
  {
    id: "EDIT-JSON-04",
    input: '{ "a" : { } , "b" : [ ] }',
    output: '{\n  "a": {},\n  "b": []\n}',
  },
])("$id 値に直さずに字下げする", ({ input, output }) => {
  expect(formatJson(input)).toBe(output);
});
