// 作る・直す・名前を直す・消すの呼び出し（docs/design/ の procedure-edit.md・procedure-rename-delete.md）。
// 一覧と中身は画面を開くたびに読む（src/queryClient.ts）ので、保存の後に捨てるものはない
import { useMutation, type UseMutationResult } from "@tanstack/react-query";
import { useRef } from "react";

import { apiClient } from "@/api/client";

import { type ApiFailure, callApi, callApiForNoContent } from "./apiResult";
import { isSavedProcedure } from "./shapes";
import type { ContractProcedure, SavedProcedure } from "./types";

/** 型は契約の JSON の形だが、本文は書いた文字をそのまま送る（読み解かない） */
function asWritten(text: string) {
  return {
    body: text as unknown as ContractProcedure,
    bodySerializer: () => text,
    headers: { "Content-Type": "application/json" },
  };
}

/** name がなければ作り、あればその手順を直す */
export function useSaveProcedure(name: string | undefined) {
  return useMutation<SavedProcedure, ApiFailure, string>({
    mutationFn: (text) =>
      callApi(
        () =>
          name === undefined
            ? apiClient.POST("/api/procedures", {
                ...asWritten(text),
                parseAs: "text",
              })
            : apiClient.PUT("/api/procedures/{name}", {
                params: { path: { name } },
                ...asWritten(text),
                parseAs: "text",
              }),
        isSavedProcedure,
      ),
  });
}

export function useRenameProcedure(name: string) {
  return useMutation<SavedProcedure, ApiFailure, string>({
    mutationFn: (newName) =>
      callApi(
        () =>
          apiClient.PATCH("/api/procedures/{name}", {
            params: { path: { name } },
            body: { name: newName },
            parseAs: "text",
          }),
        isSavedProcedure,
      ),
  });
}

export function useDeleteProcedure(name: string) {
  return useMutation<null, ApiFailure>({
    mutationFn: () =>
      callApiForNoContent(() =>
        apiClient.DELETE("/api/procedures/{name}", {
          params: { path: { name } },
          parseAs: "text",
        }),
      ),
  });
}

/**
 * 返るまでの間は、重ねて呼ばない（ボタンが押せなくなる前の二度押しも）。
 * onSaved は、返る前に画面を離れたら呼ばれない（TanStack Query の mutate の決まり）
 */
export function useSendOnce<TData, TVariables>(
  mutation: UseMutationResult<TData, ApiFailure, TVariables>,
) {
  const isSending = useRef(false);
  return (variables: TVariables, onSaved: (data: TData) => void) => {
    if (isSending.current) return;
    isSending.current = true;
    mutation.mutate(variables, {
      onSuccess: onSaved,
      onSettled: () => {
        isSending.current = false;
      },
    });
  };
}
