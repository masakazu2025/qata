import type { components } from "@/api/schema.gen";

export type ProcedureList = components["schemas"]["ProcedureList"];
export type ProcedureSummary = components["schemas"]["ProcedureSummary"];
export type RunResult = components["schemas"]["RunResult"];
export type RunValues = NonNullable<
  components["schemas"]["RunRequest"]["values"]
>;

export type SavedProcedure = Pick<ProcedureSummary, "name">;

export type ContractProcedure = components["schemas"]["procedure.schema"];
export type Parameter = NonNullable<ContractProcedure["parameters"]>[number];

/** 画面が知らない操作が後で増えても壊れないよう、操作の名前と引数は広く受ける */
export interface Operation {
  operation: string;
  arguments: Record<string, unknown>;
}

export type Procedure = Pick<
  ContractProcedure,
  "name" | "description" | "parameters"
> & { operations: Operation[] };
