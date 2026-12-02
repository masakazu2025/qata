import type { Failure } from "./apiResult";

export function CodeAndDetail({
  code,
  detail,
}: {
  code: string;
  detail: string | undefined;
}) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      <dt>code</dt>
      <dd className="font-mono break-all">{code}</dd>
      {detail !== undefined && (
        <>
          <dt>説明</dt>
          <dd className="whitespace-pre-wrap break-all">{detail}</dd>
        </>
      )}
    </dl>
  );
}

/** 読めなかったときの中身（一覧と中身の画面で共通） */
export function FailureDescription({ failure }: { failure: Failure }) {
  switch (failure.kind) {
    case "problem":
      return <CodeAndDetail code={failure.code} detail={failure.detail} />;
    case "unreadable":
      return <p>返った内容を読めませんでした（HTTP {failure.status}）</p>;
    case "unreachable":
      return <p>qata-server につながりません</p>;
  }
}
