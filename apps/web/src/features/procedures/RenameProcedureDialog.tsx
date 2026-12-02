// 名前を直す表示（docs/design/procedure-rename-delete.md）
import { type SyntheticEvent, useState } from "react";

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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useRenameProcedure, useSendOnce } from "./mutations";
import { type FailureTexts, SaveFailure } from "./SaveFailure";
import { useLeaveTo } from "./useLeaveTo";

const TEXTS: FailureTexts = {
  refused: "名前を直すのは断られました",
  unknown: "直されたかどうか分かりません。",
};

function NewNameField({
  text,
  isDisabled,
  onChange,
}: {
  text: string;
  isDisabled: boolean;
  onChange: (text: string) => void;
}) {
  return (
    <div className="space-y-1">
      <Label htmlFor="new-name">新しい名前</Label>
      <Input
        id="new-name"
        value={text}
        onChange={(event) => {
          onChange(event.target.value);
        }}
        disabled={isDisabled}
      />
    </div>
  );
}

function RenameFooter({ isSending }: { isSending: boolean }) {
  return (
    <AlertDialogFooter>
      <AlertDialogCancel disabled={isSending}>取りやめる</AlertDialogCancel>
      <Button type="submit" disabled={isSending}>
        直す
      </Button>
    </AlertDialogFooter>
  );
}

/** 表示を閉じると作り直すので、書いた名前と失敗は残らない */
function RenameContent({
  name,
  onClose,
}: {
  name: string;
  onClose: () => void;
}) {
  const [text, setText] = useState(name);
  const rename = useRenameProcedure(name);
  const send = useSendOnce(rename);
  const { toProcedure } = useLeaveTo();

  const handleSubmit = (event: SyntheticEvent) => {
    event.preventDefault();
    send(text, (saved) => {
      onClose();
      toProcedure(saved.name);
    });
  };

  return (
    <AlertDialogContent
      className="max-h-[90vh] overflow-y-auto"
      onEscapeKeyDown={(event) => {
        // 送った呼び出しは取り消せないので、返るまで閉じない
        if (rename.isPending) event.preventDefault();
      }}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <AlertDialogHeader>
          <AlertDialogTitle>手順の名前を直す</AlertDialogTitle>
          <AlertDialogDescription className="whitespace-pre-wrap break-all">
            今の名前：{name}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <NewNameField
          text={text}
          isDisabled={rename.isPending}
          onChange={setText}
        />
        {rename.isPending && <p role="status">名前を直しています</p>}
        {rename.isError && (
          <SaveFailure failure={rename.error.failure} texts={TEXTS} />
        )}
        <RenameFooter isSending={rename.isPending} />
      </form>
    </AlertDialogContent>
  );
}

export function RenameProcedureDialog({ name }: { name: string }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <AlertDialog open={isOpen} onOpenChange={setIsOpen}>
      <AlertDialogTrigger asChild>
        <Button variant="outline">名前を直す</Button>
      </AlertDialogTrigger>
      {isOpen && (
        <RenameContent
          name={name}
          onClose={() => {
            setIsOpen(false);
          }}
        />
      )}
    </AlertDialog>
  );
}
