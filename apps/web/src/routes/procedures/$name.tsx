import { createFileRoute } from "@tanstack/react-router";

import { ProcedureDetailScreen } from "@/features/procedures/ProcedureDetailScreen";

export const Route = createFileRoute("/procedures/$name")({
  component: ProcedurePage,
});

function ProcedurePage() {
  const { name } = Route.useParams();
  // key：ほかの手順に移ったら作り直し、入力と再生の結果を持ち越さない
  return <ProcedureDetailScreen key={name} name={name} />;
}
