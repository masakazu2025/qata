import { LoadFailure } from "./LoadFailure";
import { ProcedureLink } from "./ProcedureLink";
import { useProcedureList } from "./queries";
import type { ProcedureSummary } from "./types";

function Summaries({ procedures }: { procedures: ProcedureSummary[] }) {
  if (procedures.length === 0) {
    return (
      <div className="space-y-2">
        <p>保存した手順がありません。</p>
        <p>
          今は、手順は Claude Code（MCP のツール <code>create_procedure</code>
          ）で作ります。
        </p>
      </div>
    );
  }
  // 並びは qata-server が返した順のまま
  return (
    <ul aria-label="手順" className="divide-y rounded-lg border">
      {procedures.map((procedure) => (
        <li key={procedure.name} className="space-y-1 p-3">
          <div className="font-medium">
            <ProcedureLink name={procedure.name} />
          </div>
          {procedure.description !== "" && (
            <p className="text-sm whitespace-pre-wrap break-words">
              {procedure.description}
            </p>
          )}
          <p className="text-sm text-muted-foreground">
            操作 {procedure.operation_count} 個
          </p>
        </li>
      ))}
    </ul>
  );
}

function ListBody() {
  const list = useProcedureList();
  if (list.isPending) return <p role="status">読み込んでいます</p>;
  if (list.isError) {
    return (
      <LoadFailure
        title="手順の一覧を読めませんでした"
        failure={list.error.failure}
        onRetry={() => void list.refetch()}
      />
    );
  }
  return <Summaries procedures={list.data.procedures} />;
}

export function ProcedureListScreen() {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">手順の一覧</h1>
      <ListBody />
    </div>
  );
}
