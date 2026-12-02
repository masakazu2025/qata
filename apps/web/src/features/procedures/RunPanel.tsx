// 再生の欄。状態の移り方は docs/design/procedure-run.md の RUN-STATE
import { type SyntheticEvent, useState } from "react";

import { Button } from "@/components/ui/button";

import { ConfirmRunDialog } from "./ConfirmRunDialog";
import { ParameterFields } from "./ParameterFields";
import { useRunProcedure } from "./queries";
import { RunFailureView, RunResultView } from "./RunResultView";
import type { Parameter, RunValues } from "./types";
import { readValues } from "./values";

type Texts = ReadonlyMap<string, string>;
/** 確かめの表示を出している間の、送る値 */
type Confirming = { values: RunValues | undefined } | undefined;

/** 入力欄と確かめの表示の状態（画面だけの状態） */
function useRunForm(parameters: readonly Parameter[]) {
  const [texts, setTexts] = useState<Texts>(new Map());
  const [errors, setErrors] = useState<Texts>(new Map());
  const [confirming, setConfirming] = useState<Confirming>(undefined);

  const change = (name: string, text: string) => {
    setTexts((current) => new Map(current).set(name, text));
    setErrors((current) => {
      const next = new Map(current);
      next.delete(name);
      return next;
    });
  };
  const submit = () => {
    const read = readValues(parameters, texts);
    setErrors(read.isValid ? new Map() : read.errors);
    if (read.isValid) setConfirming({ values: read.values });
  };
  const close = () => {
    setConfirming(undefined);
  };
  return { texts, errors, confirming, change, submit, close };
}

/** 再生している表示と、返った結果。結果は保存しない（画面を移ると消える） */
function RunOutcome({ run }: { run: ReturnType<typeof useRunProcedure> }) {
  return (
    <section aria-label="再生の結果" aria-live="polite" className="space-y-2">
      {run.isPending && <p>再生しています</p>}
      {run.isSuccess && <RunResultView result={run.data} />}
      {run.isError && <RunFailureView failure={run.error.failure} />}
    </section>
  );
}

export function RunPanel({
  name,
  parameters,
}: {
  name: string;
  parameters: readonly Parameter[];
}) {
  const { texts, errors, confirming, change, submit, close } =
    useRunForm(parameters);
  const run = useRunProcedure(name);

  const handleSubmit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (!run.isPending) submit();
  };
  const handleStart = () => {
    // 表示が閉じる途中の二度押しで、二回呼ばない
    if (confirming === undefined) return;
    close();
    run.mutate(confirming.values);
  };

  return (
    <section aria-labelledby="run-heading" className="space-y-3">
      <h2 id="run-heading" className="font-semibold">
        再生
      </h2>
      <form noValidate onSubmit={handleSubmit} className="space-y-3">
        <ParameterFields
          parameters={parameters}
          texts={texts}
          errors={errors}
          isDisabled={run.isPending}
          onChange={change}
        />
        <Button type="submit" disabled={run.isPending}>
          再生する
        </Button>
      </form>
      <ConfirmRunDialog
        name={name}
        isOpen={confirming !== undefined}
        onStart={handleStart}
        onCancel={close}
      />
      <RunOutcome run={run} />
    </section>
  );
}
