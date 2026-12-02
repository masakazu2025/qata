import { createFileRoute } from "@tanstack/react-router";

import { ProcedureListScreen } from "@/features/procedures/ProcedureListScreen";

export const Route = createFileRoute("/")({ component: ProcedureListScreen });
