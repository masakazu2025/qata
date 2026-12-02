// 中身の画面の「直す」「名前を直す」「消す」。再生の結果を待つ間も押せる
import { Link } from "@tanstack/react-router";

import { Button } from "@/components/ui/button";

import { DeleteProcedureDialog } from "./DeleteProcedureDialog";
import { RenameProcedureDialog } from "./RenameProcedureDialog";

export function ProcedureActions({ name }: { name: string }) {
  return (
    <div className="flex flex-wrap gap-2">
      <Button asChild variant="outline">
        <Link to="/procedures/$name/edit" params={{ name }}>
          直す
        </Link>
      </Button>
      <RenameProcedureDialog name={name} />
      <DeleteProcedureDialog name={name} />
    </div>
  );
}
