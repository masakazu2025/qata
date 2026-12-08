"""アプリのコードの大きさを確かめる（決まりは .claude/skills/worker-flow/coding-rules.md）。

使い方（リポジトリの根で）：python -I .github/scripts/check_code_size.py <アプリ> [--strict]

* ソースとテストのファイルの行数（Python・TS・Go）、Python と Go の関数の行数。空行とコメントも数える
* ruff の複雑さ（mccabe の max-complexity）と引数の数（pylint の max-args）が、上限と同じか
* Go の golangci-lint の複雑さ（gocyclo の min-complexity）と引数の数（revive の argument-limit）が、上限と同じか
* 外したファイル（頭に `size-exempt: <理由>`）と、行ごとに外した数（noqa・eslint-disable）を数えて出す
* 同じ行に理由のない外し方（noqa・pyright: ignore・type: ignore・eslint-disable）を出す。知らせるだけで、落とさない
* 上限は .github/rule-limits.json の `code` にだけ書く。TS の関数の行数・複雑さ・引数は eslint が見る

`code.enforce` にあるアプリか `--strict` のときだけ、超えたら落とす。ほかは知らせるだけ。
"""

from __future__ import annotations

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

EXEMPT = re.compile(r"size-exempt:\s*\S")

LINE_EXEMPT = re.compile(
    r"noqa:[^\n]*\b(C901|PLR0913|PLR0915|PLR0912)\b"
    r"|eslint-disable[^\n]*\b(max-lines|max-lines-per-function|complexity|max-params)\b"
    r"|nolint:[^\n]*\b(gocyclo|revive)\b"
)
# 一行の外し方。規則の番号まで（eslint は、コメントの印のすぐ後の eslint-disable）
PY_SUPPRESS = re.compile(
    r"#\s*(?:noqa\b(?::\s*[A-Z]+\d+(?:[,\s]+[A-Z]+\d+)*)?|(?:pyright|type):\s*ignore\b(?:\[[^\]]*\])?)"
)
TS_SUPPRESS = re.compile(r"(?://|/\*)\s*eslint-disable\b(?P<rest>.*)")
SUFFIXES = {".py", ".ts", ".tsx", ".go"}
SKIP = {"node_modules", ".venv", "dist", "coverage", "__pycache__"}


def to_regexp(glob: str) -> re.Pattern[str]:
    """`*` はフォルダ名かファイル名の一部、`**/` は何段のフォルダでも、末尾の `**` は下のすべて。"""
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(f"^{out}$")


def matches(path: str, globs: list[str]) -> bool:
    return any(to_regexp(g).match(path) for g in globs)


def files_of(app_dir: Path) -> list[str]:
    out: list[str] = []
    for p in sorted(app_dir.rglob("*")):
        if p.suffix in SUFFIXES and p.is_file() and not SKIP & set(p.parts):
            out.append(p.as_posix())
    return out


def has_reason(line: str, suffix: str) -> bool:
    """外し方のある行に理由があるか（外していない行も True）。

    Python は規則の番号の後ろに何か書いてあること、eslint は `-- 理由` の形。
    Go の `//nolint` の理由は、golangci-lint の nolintlint が落とすので、ここでは見ない。
    """
    if suffix == ".go":
        return True
    if suffix != ".py":
        m = TS_SUPPRESS.search(line)
        return m is None or bool(re.search(r"\s--\s+(?!\*/)\S", m["rest"]))
    if not PY_SUPPRESS.search(line):
        return True
    # 外し方を全部消して、残りのコメントがあれば理由とみなす
    rest = PY_SUPPRESS.split(line)[1:]
    return any(part.strip(" \t#-") for part in rest)


def long_functions(text: str, limit: int) -> list[tuple[str, int, int]]:
    out: list[tuple[str, int, int]] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n = (node.end_lineno or node.lineno) - node.lineno + 1
            if n > limit:
                out.append((node.name, node.lineno, n))
    return out


def long_go_functions(text: str, limit: int) -> list[tuple[str, int, int]]:
    """gofmt を通した Go の、行頭の `func` から行頭の `}` までを一つの関数として数える。"""
    out: list[tuple[str, int, int]] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("func ") or line.rstrip().endswith("}"):
            continue
        end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("}")), i)
        n = end - i + 1
        if n > limit:
            name = re.sub(r"^func\s+(\([^)]*\)\s*)?", "", line).split("(")[0]
            out.append((name, i + 1, n))
    return out


def golangci_settings(app_dir: Path, code: dict[str, object]) -> list[str]:
    """YAML を読む道具は標準ライブラリにないので、決まった書き方の行を探す。"""
    config = app_dir / ".golangci.yml"
    if not config.exists():
        return []
    text = config.read_text("utf8")
    want = {
        r"min-complexity:\s*(\d+)": ("gocyclo の min-complexity", code["complexity"]),
        r"name:\s*argument-limit\s*\n\s*arguments:\s*\[(\d+)\]": ("revive の argument-limit", code["params"]),
    }
    problems = []
    for pattern, (label, value) in want.items():
        m = re.search(pattern, text)
        got = int(m[1]) if m else None
        if got != value:
            problems.append(f"{config.as_posix()}: {label} を {value} にする（今：{got}）")
    return problems


def ruff_settings(app_dir: Path, code: dict[str, object]) -> list[str]:
    pyproject = app_dir / "pyproject.toml"
    if not pyproject.exists():
        return []
    lint = tomllib.loads(pyproject.read_text("utf8")).get("tool", {}).get("ruff", {}).get("lint", {})
    want = {
        ("mccabe", "max-complexity"): code["complexity"],
        ("pylint", "max-args"): code["params"],
    }
    problems = []
    for (section, key), value in want.items():
        got = lint.get(section, {}).get(key)
        if got != value:
            problems.append(f"{pyproject.as_posix()}: [tool.ruff.lint.{section}] {key} を {value} にする（今：{got}）")
    return problems


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("使い方: python -I .github/scripts/check_code_size.py <アプリ> [--strict]", file=sys.stderr)
        return 2
    app = args[0]
    code = json.loads(Path(".github/rule-limits.json").read_text("utf8"))["code"]
    strict = "--strict" in sys.argv or app in code["enforce"]
    app_dir = Path("apps") / app

    problems = ruff_settings(app_dir, code) + golangci_settings(app_dir, code)
    exempt_files: list[str] = []
    line_exempts = 0
    no_reason: list[tuple[str, int]] = []
    for f in files_of(app_dir):
        if matches(f, code["generated"]):
            continue
        text = Path(f).read_text("utf8")
        line_exempts += len(LINE_EXEMPT.findall(text))
        suffix = Path(f).suffix
        no_reason += [(f, i) for i, line in enumerate(text.splitlines(), 1) if not has_reason(line, suffix)]
        if any(EXEMPT.search(line) for line in text.splitlines()[: code["exempt_head_lines"]]):
            exempt_files.append(f)
            continue
        is_test = matches(f, code["test_paths"])
        limit = code["test_file_lines"] if is_test else code["source_file_lines"]
        n = len(text.splitlines())
        if n > limit:
            problems.append(f"{f}: {n} 行（上限 {limit}）")
        funcs = {".py": long_functions, ".go": long_go_functions}.get(suffix)
        if funcs:
            for name, line, size in funcs(text, code["function_lines"]):
                problems.append(f"{f}:{line}: 関数 {name} が {size} 行（上限 {code['function_lines']}）")

    print(f"{app}: 頭で外したファイル {len(exempt_files)}、行ごとに外したところ {line_exempts}")
    for f in exempt_files:
        print(f"  外したファイル：{f}")
    print(f"{app}: 理由のない外し方 {len(no_reason)}（知らせるだけで、落とさない）")
    for f, line in no_reason:
        print(f"::warning file={f},line={line}::理由のない外し方。同じ行に理由を書く（coding-rules.md の「lint と型」）")
    if not problems:
        print(f"{app}: みな上限の内に収まっている（.github/rule-limits.json の code）")
        return 0
    for p in problems:
        print(f"{'' if strict else '::warning::'}{p}")
    if strict:
        print("上限を超えた。coding-rules.md の「大きさ」のとおり、app-structure.md の分け方で分ける", file=sys.stderr)
        return 1
    print(f"{app} は code.enforce に入っていないので、知らせるだけにする")
    return 0


if __name__ == "__main__":
    sys.exit(main())
