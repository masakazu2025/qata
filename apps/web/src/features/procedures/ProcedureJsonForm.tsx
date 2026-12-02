// 手順の JSON を書いて保存する欄（作る画面と直す画面で共通）。状態の移り方は
// docs/design/procedure-edit.md の EDIT-STATE
import { type SyntheticEvent, useState } from "react";

import { Button } from "@/components/ui/button";

import { useSaveProcedure, useSendOnce } from "./mutations";
import { type FailureTexts, SaveFailure } from "./SaveFailure";
import type { SavedProcedure } from "./types";

const CREATE_TEXTS: FailureTexts = {
  refused: "保存は断られました",
  unknown: "保存されたかどうか分かりません。一覧で確かめてください。",
};
const UPDATE_TEXTS: FailureTexts = {
  refused: "保存は断られました",
  unknown: "直されたかどうか分かりません。",
};

/** 手順の JSON の入力欄。直すときは、名前を直せないことを添える */
function JsonEditor({
  isEditing,
  text,
  isDisabled,
  onChange,
}: {
  isEditing: boolean;
  text: string;
  isDisabled: boolean;
  onChange: (text: string) => void;
}) {
  return (
    <>
      {isEditing && (
        <p id="name-note" className="text-sm text-muted-foreground">
          名前はここでは直せません。手順の中身の画面の「名前を直す」で直してください。
        </p>
      )}
      <textarea
        aria-label="手順の JSON"
        aria-describedby={isEditing ? "name-note" : undefined}
        value={text}
        onChange={(event) => {
          onChange(event.target.value);
        }}
        disabled={isDisabled}
        rows={18}
        spellCheck={false}
        className="w-full rounded-lg border border-input bg-transparent p-2.5 font-mono text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
      />
    </>
  );
}

/** 保存している間は、どちらも押せない（送った呼び出しは取り消せない） */
function FormButtons({
  isSaving,
  onCancel,
}: {
  isSaving: boolean;
  onCancel: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button type="submit" disabled={isSaving}>
        保存する
      </Button>
      <Button
        type="button"
        variant="outline"
        disabled={isSaving}
        onClick={onCancel}
      >
        取りやめる
      </Button>
      {isSaving && <p role="status">保存しています</p>}
    </div>
  );
}

export function ProcedureJsonForm({
  name,
  initialText,
  onSaved,
  onCancel,
}: {
  /** 直す手順の名前。作るときは undefined */
  name: string | undefined;
  initialText: string;
  onSaved: (saved: SavedProcedure) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState(initialText);
  const save = useSaveProcedure(name);
  const send = useSendOnce(save);

  const handleSubmit = (event: SyntheticEvent) => {
    event.preventDefault();
    send(text, onSaved);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <JsonEditor
        isEditing={name !== undefined}
        text={text}
        isDisabled={save.isPending}
        onChange={setText}
      />
      <FormButtons isSaving={save.isPending} onCancel={onCancel} />
      {save.isError && (
        <SaveFailure
          failure={save.error.failure}
          texts={name === undefined ? CREATE_TEXTS : UPDATE_TEXTS}
        />
      )}
    </form>
  );
}
