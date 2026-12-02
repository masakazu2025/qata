import { Link } from "@tanstack/react-router";

import { isOpenableName } from "./procedureName";

/** 手順の中身の画面へのリンク（開けない名前はリンクにしない） */
export function ProcedureLink({ name }: { name: string }) {
  if (!isOpenableName(name)) {
    return (
      <span className="whitespace-pre-wrap">
        {name}
        <span className="ml-2 text-sm text-muted-foreground">
          この名前の手順は、画面では開けません
        </span>
      </span>
    );
  }
  return (
    <Link
      to="/procedures/$name"
      params={{ name }}
      className="whitespace-pre-wrap break-all"
    >
      {name}
    </Link>
  );
}
