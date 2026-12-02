// 作る画面（docs/design/procedure-edit.md）
import { useNavigate } from "@tanstack/react-router";

import { ProcedureJsonForm } from "./ProcedureJsonForm";
import { ProcedureJsonHelp } from "./ProcedureJsonHelp";
import { useLeaveTo } from "./useLeaveTo";

/** ひな形。名前は空なので、そのまま保存すると断られる */
const TEMPLATE = JSON.stringify(
  {
    name: "",
    description: "",
    operations: [{ operation: "wait", arguments: { milliseconds: 1000 } }],
  },
  null,
  2,
);

export function NewProcedureScreen() {
  const navigate = useNavigate();
  const { toProcedure } = useLeaveTo();
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">手順を作る</h1>
      <ProcedureJsonForm
        name={undefined}
        initialText={TEMPLATE}
        onSaved={(saved) => {
          toProcedure(saved.name);
        }}
        onCancel={() => void navigate({ to: "/" })}
      />
      <ProcedureJsonHelp />
    </div>
  );
}
