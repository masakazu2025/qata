import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import type { Parameter } from "./types";

export function ParameterFields({
  parameters,
  texts,
  errors,
  isDisabled,
  onChange,
}: {
  parameters: readonly Parameter[];
  texts: ReadonlyMap<string, string>;
  errors: ReadonlyMap<string, string>;
  isDisabled: boolean;
  onChange: (name: string, text: string) => void;
}) {
  return parameters.map(({ name, type }) => {
    const id = `value-${name}`;
    const error = errors.get(name);
    return (
      <div key={name} className="space-y-1">
        <Label htmlFor={id}>
          {name}（{type}）
        </Label>
        <Input
          id={id}
          type="text"
          inputMode={type === "integer" ? "numeric" : "text"}
          autoComplete="off"
          value={texts.get(name) ?? ""}
          disabled={isDisabled}
          aria-invalid={error !== undefined}
          aria-describedby={error === undefined ? undefined : `${id}-error`}
          onChange={(event) => {
            onChange(name, event.target.value);
          }}
        />
        {error !== undefined && (
          <p
            id={`${id}-error`}
            role="alert"
            className="text-sm text-destructive"
          >
            {error}
          </p>
        )}
      </div>
    );
  });
}
