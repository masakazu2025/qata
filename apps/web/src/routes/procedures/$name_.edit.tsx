// ファイル名の $name_ の _ は、中身の画面の中に入れ子にしないための TanStack Router の書き方
import { createFileRoute } from "@tanstack/react-router";

import { EditProcedureScreen } from "@/features/procedures/EditProcedureScreen";

export const Route = createFileRoute("/procedures/$name_/edit")({
  component: EditPage,
});

function EditPage() {
  const { name } = Route.useParams();
  // key：ほかの手順に移ったら作り直し、書きかけを持ち越さない
  return <EditProcedureScreen key={name} name={name} />;
}
