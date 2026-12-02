import { Button } from "@/components/ui/button";

import type { Failure } from "./apiResult";
import { FailureDescription } from "./FailureDescription";

/** 名前で指した手順を読めなかったとき（中身の画面と直す画面で共通） */
export function ProcedureLoadFailure({
  failure,
  onRetry,
}: {
  failure: Failure;
  onRetry: () => void;
}) {
  if (failure.kind === "problem" && failure.code === "procedure_not_found") {
    return <p role="alert">この名前の手順はありません。</p>;
  }
  return (
    <LoadFailure
      title="手順を読めませんでした"
      failure={failure}
      onRetry={onRetry}
    />
  );
}

export function LoadFailure({
  title,
  failure,
  onRetry,
}: {
  title: string;
  failure: Failure;
  onRetry: () => void;
}) {
  return (
    <div role="alert" className="space-y-3">
      <p className="font-medium text-destructive">{title}</p>
      <FailureDescription failure={failure} />
      <Button variant="outline" onClick={onRetry}>
        読み直す
      </Button>
    </div>
  );
}
