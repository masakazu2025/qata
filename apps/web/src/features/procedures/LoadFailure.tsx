import { Button } from "@/components/ui/button";

import type { Failure } from "./apiResult";
import { FailureDescription } from "./FailureDescription";

export function LoadFailure({
  title,
  failure,
  onRetry,
}: {
  title: string;
  failure: Failure;
  onRetry: () => void;
}) {
  return (
    <div role="alert" className="space-y-3">
      <p className="font-medium text-destructive">{title}</p>
      <FailureDescription failure={failure} />
      <Button variant="outline" onClick={onRetry}>
        読み直す
      </Button>
    </div>
  );
}
