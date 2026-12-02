// 手順の JSON の書き方（作る画面と直す画面で共通）。形の正は contracts/schemas/procedure.schema.json。
// 上限の数とキーの名前の一覧は、写さずに契約から読む
import keyNameSchema from "../../../../../contracts/schemas/key-name.schema.json";
import procedureSchema from "../../../../../contracts/schemas/procedure.schema.json";
import positionSchema from "../../../../../contracts/schemas/screen-position.schema.json";

const { name, description, parameters, operations } =
  procedureSchema.properties;
const { parameterName, values } = procedureSchema.$defs;
const parameterDescription = parameters.items.properties.description;
const textValue = values.additionalProperties.oneOf.find(
  (shape) => shape.type === "string",
);
const wait = operations.items.oneOf.find(
  (shape) => shape.properties.operation.const === "wait",
);
const milliseconds =
  wait?.properties.arguments.properties.milliseconds?.oneOf.find(
    (shape) => shape.type === "integer",
  );

const range = (min: number | undefined, max: number | undefined) =>
  `${String(min)}〜${String(max)}`;

const FIELDS = [
  [
    "name",
    `必須。手順の名前。${range(name.minLength, name.maxLength)} 文字。/ と制御文字は使えず、前後に空白を置けない`,
  ],
  ["description", `任意。説明。${String(description.maxLength)} 文字まで`],
  [
    "parameters",
    `任意。${range(parameters.minItems, parameters.maxItems)} 個の {"name", "type", "description"}。name は英小文字で始め、英小文字・数字・_ を使う（形は ${parameterName.pattern}）。type は "string" か "integer"。description は任意で ${String(parameterDescription.maxLength)} 文字まで`,
  ],
  [
    "operations",
    `必須。${range(operations.minItems, operations.maxItems)} 個の {"operation": 操作の名前, "arguments": 引数}。上から順に実行する`,
  ],
] as const;

const OPERATIONS = [
  ["take_screenshot", "{}（引数なし）"],
  ["press_key", '{"key": "KeyA"}。key はキーの名前（下の一覧）'],
  [
    "tap_screen",
    `{"x": 10, "y": 20}。画面の画素の位置で、${String(positionSchema.properties.x.minimum)} 以上の整数`,
  ],
  [
    "wait",
    `{"milliseconds": 1000}。${range(milliseconds?.minimum, milliseconds?.maximum)}`,
  ],
  [
    "call_procedure",
    `{"name": "呼ぶ手順の名前", "values": {"パラメータの名前": 値}}。values は、呼ぶ手順にパラメータがあるときに書く。値は ${String(textValue?.maxLength)} 文字までの文字か整数`,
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
