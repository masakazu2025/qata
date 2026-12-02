import { readFileSync } from "node:fs";
import path from "node:path";

import js from "@eslint/js";
import pluginQuery from "@tanstack/eslint-plugin-query";
import pluginRouter from "@tanstack/eslint-plugin-router";
import reactHooks from "eslint-plugin-react-hooks";
import { defineConfig, globalIgnores } from "eslint/config";
import globals from "globals";
import tseslint from "typescript-eslint";

// 関数の行数・複雑さ・引数の上限は、リポジトリの決まり（.github/rule-limits.json の code）を読んで使う。
// ここに数を写さない（決まりは .claude/skills/worker-flow/coding-rules.md）
const limits = JSON.parse(
  readFileSync(
    new URL("../../.github/rule-limits.json", import.meta.url),
    "utf8",
  ),
).code;
// 欄の名前が変わる・消えると、規則が黙って緩むので、数でなければ設定の誤りとして止める
for (const key of ["complexity", "function_lines", "params"]) {
  if (!Number.isInteger(limits?.[key])) {
    throw new Error(
      `.github/rule-limits.json の code.${key} が整数でない（今：${String(limits?.[key])}）`,
    );
  }
}

// 部品のファイルの名前を PascalCase.tsx（テストは PascalCase.test.tsx）にそろえる
const componentFileName = {
  meta: {
    type: "suggestion",
    schema: [],
    messages: {
      pascalCase:
        "部品のファイルの名前は PascalCase.tsx にする（テストは PascalCase.test.tsx）。今：{{name}}",
    },
  },
  create(context) {
    return {
      Program(node) {
        const name = path.basename(context.filename);
        const stem = name.replace(/(\.test)?\.tsx$/, "");
        if (!/^[A-Z][A-Za-z0-9]*$/.test(stem)) {
          context.report({ node, messageId: "pascalCase", data: { name } });
        }
      },
    };
  },
};

// 名前の決まり（coding-rules.md の「命名」）。変数・関数は camelCase、型・部品は PascalCase
const namingConvention = [
  "error",
  { selector: "default", format: ["camelCase"] },
  { selector: "import", format: ["camelCase", "PascalCase"] },
  // PascalCase：部品と、TanStack Router の Route。UPPER_CASE：決まった値
  {
    selector: "variable",
    format: ["camelCase", "PascalCase", "UPPER_CASE"],
  },
  // 契約の欄（snake_case）を分けて受けるため、分けた名前は決まりの外にする。
  // ただし真偽は下の is・has の決まりが勝つので外れない。分けるときに付け直す（{ is_done: isDone }）
  { selector: "variable", modifiers: ["destructured"], format: null },
  { selector: "function", format: ["camelCase", "PascalCase"] },
  // 使わない引数は _ で始めてよい
  { selector: "parameter", format: ["camelCase"], leadingUnderscore: "allow" },
  {
    selector: ["variable", "parameter"],
    types: ["boolean"],
    format: ["PascalCase"],
    prefix: ["is", "has"],
  },
  { selector: "typeLike", format: ["PascalCase"] },
  { selector: "enumMember", format: ["PascalCase"] },
  // 欄の名前は、契約の JSON（snake_case）や HTTP のヘッダーに合わせるので、決まりの外にする
  {
    selector: [
      "objectLiteralProperty",
      "objectLiteralMethod",
      "typeProperty",
      "typeMethod",
    ],
    format: null,
  },
];

// import の向き（app-structure.md の「import の向き」）。src の下の folder を指す import を禁じる形
const forbid = (folder, message) => ({
  regex: `^(@/|\\.\\.?/(\\.\\./)*)${folder}(/|$)`,
  message: `${message}（app-structure.md の「import の向き」）`,
});
const noRoutes = forbid(
  "routes",
  "src/routes は口なので、ほかから import しない",
);
const noApi = forbid("api", "src/api を使うのは src/features だけ");
const noFeatures = forbid("features", "ここから src/features は import しない");
const noComponents = forbid(
  "components",
  "src/api は画面の部品を import しない",
);
const restrict = (...patterns) => ({
  "no-restricted-imports": ["error", { patterns }],
});

export default defineConfig([
  globalIgnores([
    "dist",
    "coverage",
    "playwright-report",
    "test-results",
    // 機械で作るファイル（画面の定義と、server の OpenAPI から作る型）
    "src/routeTree.gen.ts",
    "src/api/*.gen.ts",
  ]),
  {
    files: ["**/*.{ts,tsx}"],
    extends: [
      js.configs.recommended,
      tseslint.configs.strictTypeChecked,
      reactHooks.configs.flat["recommended-latest"],
      pluginQuery.configs["flat/recommended"],
      pluginRouter.configs["flat/recommended"],
    ],
    languageOptions: {
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      "@typescript-eslint/naming-convention": namingConvention,
      complexity: ["error", limits.complexity],
      // 空行とコメントも数える
      "max-lines-per-function": [
        "error",
        {
          max: limits.function_lines,
          skipBlankLines: false,
          skipComments: false,
        },
      ],
      "@typescript-eslint/max-params": ["error", { max: limits.params }],
    },
  },
  {
    // 部品のファイル。画面の定義（src/routes）は TanStack Router の名前の付け方に、
    // shadcn/ui の部品（src/components/ui）はその道具の名前に、入口（src/main.tsx）は Vite に従う
    files: ["src/**/*.tsx", "tests/**/*.tsx"],
    ignores: ["src/routes/**", "src/components/ui/**", "src/main.tsx"],
    plugins: { qata: { rules: { "component-file-name": componentFileName } } },
    rules: { "qata/component-file-name": "error" },
  },
  {
    // shadcn/ui の道具が作る部品は、名前（asChild など）をその道具に合わせる
    files: ["src/components/ui/**/*.tsx"],
    rules: { "@typescript-eslint/naming-convention": "off" },
  },
  // import の向き。同じ規則は後の組で上書きされるので、一つのファイルには一つの組だけを当てる
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: [
      "src/api/**",
      "src/features/**",
      "src/components/**",
      "src/routes/**",
    ],
    rules: restrict(noRoutes, noApi),
  },
  { files: ["src/routes/**/*.{ts,tsx}"], rules: restrict(noApi) },
  { files: ["src/features/**/*.{ts,tsx}"], rules: restrict(noRoutes) },
  {
    files: ["src/components/**/*.{ts,tsx}"],
    rules: restrict(noRoutes, noApi, noFeatures),
  },
  {
    files: ["src/api/**/*.ts"],
    rules: restrict(noRoutes, noFeatures, noComponents),
  },
  {
    files: ["**/*.js"],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.node },
  },
]);
