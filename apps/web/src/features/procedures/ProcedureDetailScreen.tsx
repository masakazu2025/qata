import { Link } from "@tanstack/react-router";

import { LoadFailure } from "./LoadFailure";
import { OperationList } from "./OperationList";
import { isOpenableName } from "./procedureName";
import { useProcedure } from "./queries";
import { RunPanel } from "./RunPanel";
import type { Parameter, Procedure } from "./types";

function Parameters({ parameters }: { parameters: Parameter[] }) {
  return (
    <section aria-labelledby="parameters-heading" className="space-y-2">
      <h2 id="parameters-heading" className="font-semibold">
        パラメータ
      </h2>
      <ul aria-label="パラメータ" className="divide-y rounded-lg border">
        {parameters.map((parameter) => (
          <li key={parameter.name} className="flex flex-wrap gap-x-3 p-3">
            <code className="font-semibold">{parameter.name}</code>
            <code>{parameter.type}</code>
            <span className="whitespace-pre-wrap break-words">
              {parameter.description}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Contents({ procedure }: { procedure: Procedure }) {
  const parameters = procedure.parameters ?? [];
  return (
    <>
      {procedure.description !== undefined && (
        <p className="whitespace-pre-wrap break-words">
          {procedure.description}
        </p>
      )}
      {parameters.length > 0 && <Parameters parameters={parameters} />}
      <RunPanel name={procedure.name} parameters={parameters} />
      <section aria-labelledby="operations-heading" className="space-y-2">
        <h2 id="operations-heading" className="font-semibold">
          操作
        </h2>
        <OperationList operations={procedure.operations} />
      </section>
    </>
  );
}

function DetailBody({ name }: { name: string }) {
  const procedure = useProcedure(name);
  if (procedure.isPending) return <p role="status">読み込んでいます</p>;
  if (procedure.isError) {
    const { failure } = procedure.error;
    if (failure.kind === "problem" && failure.code === "procedure_not_found") {
      return <p role="alert">この名前の手順はありません。</p>;
    }
    return (
      <LoadFailure
        title="手順を読めませんでした"
        failure={failure}
        onRetry={() => void procedure.refetch()}
      />
    );
  }
  return <Contents procedure={procedure.data} />;
}

/** 名前ごとに作り直して使う（入力と再生の結果を、ほかの手順に持ち越さない） */
export function ProcedureDetailScreen({ name }: { name: string }) {
  return (
    <div className="space-y-4">
      <Link to="/">一覧に戻る</Link>
      <h1 className="text-xl font-semibold whitespace-pre-wrap break-all">
        {name}
      </h1>
      {isOpenableName(name) ? (
        <DetailBody name={name} />
      ) : (
        <p role="alert">この名前の手順は、画面では開けません。</p>
      )}
    </div>
  );
}
