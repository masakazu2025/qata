import { createFileRoute } from "@tanstack/react-router";

import { NewProcedureScreen } from "@/features/procedures/NewProcedureScreen";

export const Route = createFileRoute("/new")({ component: NewProcedureScreen });
