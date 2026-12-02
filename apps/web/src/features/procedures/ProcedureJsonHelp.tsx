// 手順の JSON の書き方（作る画面と直す画面で共通）。形の正は contracts/schemas/procedure.schema.json。
// キーの名前の一覧は、写さずに契約から読む
import keyNameSchema from "../../../../../contracts/schemas/key-name.schema.json";

const FIELDS = [
  [
    "name",
    "必須。手順の名前。1〜64 文字。/ と制御文字は使えず、前後に空白を置けない",
  ],
  ["description", "任意。説明。500 文字まで"],
  [
    "parameters",
    '任意。1〜20 個の {"name", "type", "description"}。name は英小文字で始め、英小文字・数字・_ で 32 文字まで。type は "string" か "integer"。description は任意で 200 文字まで',
  ],
  [
    "operations",
    '必須。1〜100 個の {"operation": 操作の名前, "arguments": 引数}。上から順に実行する',
  ],
] as const;

const OPERATIONS = [
  ["take_screenshot", "{}（引数なし）"],
  ["press_key", '{"key": "KeyA"}。key はキーの名前（下の一覧）'],
  ["tap_screen", '{"x": 10, "y": 20}。画面の画素の位置で、0 以上の整数'],
  ["wait", '{"milliseconds": 1000}。1〜60000'],
  [
    "call_procedure",
    '{"name": "呼ぶ手順の名前", "values": {"パラメータの名前": 値}}。values は、呼ぶ手順にパラメータがあるときに書く。値は 500 文字までの文字か整数',
  ],
] as const;

function Terms({ terms }: { terms: readonly (readonly [string, string])[] }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      {terms.map(([term, description]) => (
        <div key={term} className="contents">
          <dt>
            <code>{term}</code>
          </dt>
          <dd className="break-words">{description}</dd>
        </div>
      ))}
    </dl>
  );
}

export function ProcedureJsonHelp() {
  return (
    <section
      aria-labelledby="help-heading"
      className="space-y-3 border-t pt-4 text-sm"
    >
      <h2 id="help-heading" className="font-semibold">
        手順の書き方
      </h2>
      <Terms terms={FIELDS} />
      <h3 className="font-semibold">操作と引数（arguments）</h3>
      <Terms terms={OPERATIONS} />
      <h3 className="font-semibold">パラメータの参照</h3>
      <p>
        <code>key</code>・<code>x</code>・<code>y</code>・
        <code>milliseconds</code>・<code>call_procedure</code> の{" "}
        <code>values</code> の値には、値の代わりに{" "}
        <code>{'{"parameter": "名前"}'}</code> を書けます。名前は{" "}
        <code>parameters</code>{" "}
        に書いたもので、再生のときに渡した値に置き換わります。
      </p>
      <details>
        <summary>キーの名前の一覧</summary>
        <p className="font-mono break-words">{keyNameSchema.enum.join(" ")}</p>
      </details>
    </section>
  );
}
