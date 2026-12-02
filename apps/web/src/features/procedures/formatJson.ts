// JSON の文字を、値に直さずに字下げし直す（docs/design/procedure-edit.md の「字下げ」）。
// 値に直してから書き直すと、大きな整数が丸まり、そのまま保存すると中身が変わる

/** 文字、区切りの記号、それ以外（数・true・false・null）。間の空白は拾わない */
const TOKENS = /"(?:\\.|[^"\\])*"|[{}[\],:]|[^\s{}[\],:"]+/g;
const OPENERS = new Set(["{", "["]);
const CLOSERS = new Set(["}", "]"]);

export function formatJson(text: string): string {
  const tokens: string[] = text.match(TOKENS) ?? [];
  let depth = 0;
  const newline = () => `\n${"  ".repeat(depth)}`;
  const pieces = tokens.map((token, index) => {
    if (OPENERS.has(token)) {
      depth += 1;
      // 空の {} と [] は、一行のまま
      return CLOSERS.has(tokens[index + 1] ?? "") ? token : token + newline();
    }
    if (CLOSERS.has(token)) {
      depth -= 1;
      return OPENERS.has(tokens[index - 1] ?? "") ? token : newline() + token;
    }
    if (token === ",") return token + newline();
    return token === ":" ? ": " : token;
  });
  return pieces.join("");
}
