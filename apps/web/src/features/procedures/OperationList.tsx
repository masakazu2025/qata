// 操作の並びの出し方（docs/design/procedure-detail.md の DETAIL-OP）
import type { ReactNode } from "react";

import { isRecord } from "./apiResult";
import { ProcedureLink } from "./ProcedureLink";
import type { Operation } from "./types";

type Arguments = Record<string, unknown>;
/** 引数の出し方。null は出すものがない、undefined は知っている形でない */
type Describe = (args: Arguments) => ReactNode;

function isReference(value: unknown): value is Record<"parameter", string> {
  return (
    isRecord(value) &&
    Object.keys(value).length === 1 &&
    typeof value.parameter === "string"
  );
}

function isValue(value: unknown, type: "string" | "number"): boolean {
  return typeof value === type || isReference(value);
}

function hasOnly(args: Arguments, keys: readonly string[]): boolean {
  return Object.keys(args).every((key) => keys.includes(key));
}

/** 書いたとおりの値と、パラメータの参照を見分けて出す */
function Value({ value, isQuoted }: { value: unknown; isQuoted?: boolean }) {
  if (isReference(value)) {
    return (
      <span className="rounded-md border border-dashed bg-muted px-1.5 text-sm">
        パラメータ <code className="font-semibold">{value.parameter}</code>
      </span>
    );
  }
  const text =
    isQuoted === true || typeof value !== "string"
      ? JSON.stringify(value)
      : value;
  return <code className="whitespace-pre-wrap break-all">{text}</code>;
}

const describeScreenshot: Describe = (args) =>
  hasOnly(args, []) ? null : undefined;

const describeKey: Describe = (args) =>
  hasOnly(args, ["key"]) && isValue(args.key, "string") ? (
    <Value value={args.key} />
  ) : undefined;

const describeTap: Describe = (args) =>
  hasOnly(args, ["x", "y"]) &&
  isValue(args.x, "number") &&
  isValue(args.y, "number") ? (
    <span>
      位置 (<Value value={args.x} />, <Value value={args.y} />)
    </span>
  ) : undefined;

const describeWait: Describe = (args) =>
  hasOnly(args, ["milliseconds"]) && isValue(args.milliseconds, "number") ? (
    <span>
      <Value value={args.milliseconds} /> ミリ秒
    </span>
  ) : undefined;

function isPassedValues(values: unknown): values is Arguments {
  return (
    isRecord(values) &&
    Object.values(values).every(
      (value) => isValue(value, "string") || typeof value === "number",
    )
  );
}

const describeCall: Describe = (args) => {
  const { name, values = {} } = args;
  if (!hasOnly(args, ["name", "values"]) || typeof name !== "string") {
    return undefined;
  }
  if (!isPassedValues(values)) return undefined;
  return (
    <div>
      <span>
        呼ぶ手順 <ProcedureLink name={name} />
      </span>
      {Object.keys(values).length > 0 && (
        <ul aria-label="渡す値" className="mt-1 ml-4 list-disc">
          {Object.entries(values).map(([parameter, value]) => (
            <li key={parameter}>
              <code>{parameter}</code> ＝ <Value value={value} isQuoted />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

// Map で引く（操作の名前が object の持ち物の名前でも、知らない操作として出せるように）
const describers = new Map<string, Describe>([
  ["take_screenshot", describeScreenshot],
  ["press_key", describeKey],
  ["tap_screen", describeTap],
  ["wait", describeWait],
  ["call_procedure", describeCall],
]);

function OperationArguments({ operation }: { operation: Operation }) {
  const described = describers.get(operation.operation)?.(operation.arguments);
  if (described !== undefined) return described;
  // 知らない操作・知らない引数は、落とさずに JSON のまま出す
  return (
    <code className="whitespace-pre-wrap break-all">
      {JSON.stringify(operation.arguments)}
    </code>
  );
}

export function OperationList({ operations }: { operations: Operation[] }) {
  return (
    <ol aria-label="操作" className="divide-y rounded-lg border">
      {operations.map((operation, index) => (
        // 並びは変わらないので、番号を key にする
        <li key={index} className="flex flex-wrap items-start gap-x-3 p-3">
          <span className="w-8 text-right text-muted-foreground">
            {index + 1}.
          </span>
          <code className="font-semibold">{operation.operation}</code>
          <div className="min-w-0 flex-1">
            <OperationArguments operation={operation} />
          </div>
        </li>
      ))}
    </ol>
  );
}
