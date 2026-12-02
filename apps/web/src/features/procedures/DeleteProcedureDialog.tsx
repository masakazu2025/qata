// 消す前の確かめの表示（docs/design/procedure-rename-delete.md）。初めのフォーカスは「取りやめる」
import { useState } from "react";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";

import { useDeleteProcedure, useSendOnce } from "./mutations";
import { type FailureTexts, SaveFailure } from "./SaveFailure";
import { useLeaveTo } from "./useLeaveTo";

const TEXTS: FailureTexts = {
  refused: "消すのは断られました",
  unknown: "消されたかどうか分かりません。",
};

/** 表示を閉じると作り直すので、前の失敗は残らない */
function DeleteContent({ name }: { name: string }) {
  const remove = useDeleteProcedure(name);
  const send = useSendOnce(remove);
  const { toList } = useLeaveTo();

  return (
    <AlertDialogContent
      className="max-h-[90vh] overflow-y-auto"
      onEscapeKeyDown={(event) => {
        // 送った呼び出しは取り消せないので、返るまで閉じない
        if (remove.isPending) event.preventDefault();
      }}
    >
      <AlertDialogHeader>
        <AlertDialogTitle className="whitespace-pre-wrap break-all">
          手順「{name}」を消しますか
        </AlertDialogTitle>
        <AlertDialogDescription>消すと元に戻せません。</AlertDialogDescription>
      </AlertDialogHeader>
      {remove.isPending && <p role="status">消しています</p>}
      {remove.isError && (
        <SaveFailure failure={remove.error.failure} texts={TEXTS} />
      )}
      <AlertDialogFooter>
        <AlertDialogCancel disabled={remove.isPending}>
          取りやめる
        </AlertDialogCancel>
        {/* AlertDialogAction は押すと閉じるので使わない（断られたら表示に出す） */}
        <Button
          variant="destructive"
          disabled={remove.isPending}
          onClick={() => {
            send(undefined, toList);
          }}
        >
          消す
        </Button>
      </AlertDialogFooter>
    </AlertDialogContent>
  );
}

export function DeleteProcedureDialog({ name }: { name: string }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <AlertDialog open={isOpen} onOpenChange={setIsOpen}>
      <AlertDialogTrigger asChild>
        <Button variant="outline">消す</Button>
      </AlertDialogTrigger>
      {isOpen && <DeleteContent name={name} />}
    </AlertDialog>
  );
}
