// @vitest-environment node
// src/api/schema.gen.ts が、今の契約から作ったものと同じか（契約を直接の正にする）
import { readFileSync } from "node:fs";

import openapiTS, { astToString, COMMENT_HEADER } from "openapi-typescript";
import { expect, it } from "vitest";

const contract = new URL(
  "../../../../contracts/qata-server/openapi.yaml",
  import.meta.url,
);
const generated = new URL("../../src/api/schema.gen.ts", import.meta.url);

const normalized = (text: string) => text.replaceAll("\r\n", "\n");

it("型は今の契約と合っている（違えば npm run gen:api で作り直す）", async () => {
  const expected = COMMENT_HEADER + astToString(await openapiTS(contract));

  expect(normalized(readFileSync(generated, "utf8"))).toBe(
    normalized(expected),
  );
});
