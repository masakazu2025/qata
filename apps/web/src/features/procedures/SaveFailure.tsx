// 作る・直す・名前を直す・消すができなかったときの中身
import type { Failure } from "./apiResult";
import { CodeAndDetail, FailureDescription } from "./FailureDescription";

export interface FailureTexts {
  /** 断られたことの見出し */
  refused: string;
  /** どうなったか分からないときに添える文 */
  unknown: string;
}

function Body({ failure, texts }: { failure: Failure; texts: FailureTexts }) {
  if (failure.kind === "problem") {
    return (
      <>
        <p className="font-medium text-destructive">{texts.refused}</p>
        <CodeAndDetail code={failure.code} detail={failure.detail} />
      </>
    );
  }
  return (
    <>
      {failure.kind === "unreadable" ? (
        <FailureDescription failure={failure} />
      ) : (
        <p>
          結果が返りませんでした（qata-server
          につながらないか、接続が切れました）。
        </p>
      )}
      <p>{texts.unknown}</p>
    </>
  );
}

export function SaveFailure({
  failure,
  texts,
}: {
  failure: Failure;
  texts: FailureTexts;
}) {
  return (
    <div role="alert" className="space-y-2 text-left">
      <Body failure={failure} texts={texts} />
    </div>
  );
}
