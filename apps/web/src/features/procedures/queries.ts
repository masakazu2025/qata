// qata-server のデータは TanStack Query で持つ（docs/adr/0001）。読み方の決まりは src/queryClient.ts
import { useMutation, useQuery } from "@tanstack/react-query";

import { apiClient } from "@/api/client";

import { type ApiFailure, callApi, callApiForText } from "./apiResult";
import { formatJson } from "./formatJson";
import { isProcedure, isProcedureList, isRunResult } from "./shapes";
import type { Procedure, ProcedureList, RunResult, RunValues } from "./types";

export function useProcedureList() {
  return useQuery<ProcedureList, ApiFailure>({
    queryKey: ["procedures"],
    queryFn: () =>
      callApi(
        () => apiClient.GET("/api/procedures", { parseAs: "text" }),
        isProcedureList,
      ),
  });
}

export function useProcedure(name: string) {
  return useQuery<Procedure, ApiFailure>({
    queryKey: ["procedures", name],
    queryFn: () =>
      callApi(
        () =>
          apiClient.GET("/api/procedures/{name}", {
            params: { path: { name } },
            parseAs: "text",
          }),
        isProcedure,
      ),
  });
}

/** 直す画面の入力欄に入れる、字下げした手順の JSON */
export function useProcedureJson(name: string) {
  return useQuery<string, ApiFailure>({
    queryKey: ["procedures", name, "json"],
    queryFn: async () =>
      formatJson(
        await callApiForText(
          () =>
            apiClient.GET("/api/procedures/{name}", {
              params: { path: { name } },
              parseAs: "text",
            }),
          isProcedure,
        ),
      ),
  });
}

/** values がない（パラメータのない手順）なら、本文は {}。画面の側で時間は切らない */
export function useRunProcedure(name: string) {
  return useMutation<RunResult, ApiFailure, RunValues | undefined>({
    mutationFn: (values) =>
      callApi(
        () =>
          apiClient.POST("/api/procedures/{name}/runs", {
            params: { path: { name } },
            body: values === undefined ? {} : { values },
            parseAs: "text",
          }),
        isRunResult,
      ),
  });
}
