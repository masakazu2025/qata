// 再生の結果の出し方（docs/design/procedure-run.md の RUN-RESULT）
import type { ReactNode } from "react";

import type { Failure } from "./apiResult";
import { CodeAndDetail } from "./FailureDescription";
import type { RunResult } from "./types";

type Completed = Extract<RunResult, { outcome: "completed" }>;
type Stopped = Extract<RunResult, { outcome: "stopped" }>;

function Heading({ children }: { children: ReactNode }) {
  return <p className="font-medium whitespace-pre-wrap">{children}</p>;
}

function CompletedView({ result }: { result: Completed }) {
  return (
    <>
      <Heading>
        手順 {result.procedure_name} を再生しました（操作{" "}
        {result.operation_count} 個）
      </Heading>
      {result.images.length === 0 ? (
        <p>撮った画像はありません</p>
      ) : (
        <ol aria-label="撮った画像" className="space-y-4">
          {result.images.map((image, index) => (
            // 撮った順の並びは変わらないので、番号を key にする
            <li key={index}>
              <figure className="space-y-1">
                <figcaption>撮った画像 {index + 1}</figcaption>
                <img
                  src={`data:image/png;base64,${image.data}`}
                  alt={`撮った画像 ${String(index + 1)}`}
                  className="h-auto max-w-full border"
                />
              </figure>
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

function StoppedView({ result }: { result: Stopped }) {
  return (
    <>
      <Heading>手順 {result.procedure_name} は途中で止まりました</Heading>
      <p>止まった場所</p>
      <ol aria-label="止まった場所" className="ml-4 list-disc">
        {result.stopped_at.map((step, index) => (
          <li key={index} className="whitespace-pre-wrap">
            {`手順 ${step.procedure_name} の ${String(step.operation_number)} 番目の操作（${step.operation}）`}
          </li>
        ))}
      </ol>
      <CodeAndDetail code={result.code} detail={result.detail} />
      <p>止まった操作より前の操作は実行済みで、元に戻していません</p>
    </>
  );
}

export function RunResultView({ result }: { result: RunResult }) {
  return result.outcome === "completed" ? (
    <CompletedView result={result} />
  ) : (
    <StoppedView result={result} />
  );
}

/** 結果を受け取れなかったとき（断られた・返らなかった・読めない応答） */
export function RunFailureView({ failure }: { failure: Failure }) {
  switch (failure.kind) {
    case "problem":
      return (
        <>
          <Heading>再生は断られました</Heading>
          <CodeAndDetail code={failure.code} detail={failure.detail} />
        </>
      );
    case "unreadable":
      return (
        <>
          <Heading>
            返った内容を読めませんでした（HTTP {failure.status}）
          </Heading>
          <p>再生されたかは分かりません</p>
        </>
      );
    case "unreachable":
      return (
        <>
          <Heading>再生の結果が返りませんでした</Heading>
          <p>
            qata-server
            につながらないか、接続が切れました。操作の一部が実行されたかもしれません
          </p>
        </>
      );
  }
}
