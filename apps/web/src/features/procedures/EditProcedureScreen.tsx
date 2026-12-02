// 直す画面（docs/design/procedure-edit.md）
import { Link, useNavigate } from "@tanstack/react-router";

import { ProcedureLoadFailure } from "./LoadFailure";
import { ProcedureJsonForm } from "./ProcedureJsonForm";
import { ProcedureJsonHelp } from "./ProcedureJsonHelp";
import { isOpenableName } from "./procedureName";
import { useProcedureJson } from "./queries";
import { useLeaveTo } from "./useLeaveTo";

function EditBody({ name }: { name: string }) {
  const procedure = useProcedureJson(name);
  const navigate = useNavigate();
  const { toProcedure } = useLeaveTo();

  if (procedure.isPending) return <p role="status">読み込んでいます</p>;
  if (procedure.isError) {
    return (
      <ProcedureLoadFailure
        failure={procedure.error.failure}
        onRetry={() => void procedure.refetch()}
      />
    );
  }
  return (
    <>
      <ProcedureJsonForm
        name={name}
        initialText={procedure.data}
        onSaved={() => {
          toProcedure(name);
        }}
        onCancel={() =>
          void navigate({ to: "/procedures/$name", params: { name } })
        }
      />
      <ProcedureJsonHelp />
    </>
  );
}

/** 名前ごとに作り直して使う（書きかけを、ほかの手順に持ち越さない） */
export function EditProcedureScreen({ name }: { name: string }) {
  return (
    <div className="space-y-4">
      <Link to="/">一覧に戻る</Link>
      <h1 className="text-xl font-semibold">手順を直す</h1>
      <p className="font-medium whitespace-pre-wrap break-all">{name}</p>
      {isOpenableName(name) ? (
        <EditBody name={name} />
      ) : (
        <p role="alert">この名前の手順は、画面では開けません。</p>
      )}
    </div>
  );
}
