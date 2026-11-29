"""アプリのコードの大きさを確かめる（決まりは .claude/skills/worker-flow/coding-rules.md）。

使い方（リポジトリの根で）：python -I .github/scripts/check_code_size.py <アプリ> [--strict]

* ソースとテストのファイルの行数（Python と TS）、Python の関数の行数。空行とコメントも数える
* ruff の複雑さ（mccabe の max-complexity）と引数の数（pylint の max-args）が、上限と同じか
* 外したファイル（頭に `size-exempt: <理由>`）と、行ごとに外した数（noqa・eslint-disable）を数えて出す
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
EXEMPT_HEAD = 5  # 頭の何行に書くか
LINE_EXEMPT = re.compile(
    r"noqa:[^\n]*\b(C901|PLR0913|PLR0915|PLR0912)\b"
    r"|eslint-disable[^\n]*\b(max-lines|max-lines-per-function|complexity|max-params)\b"
)
SUFFIXES = {".py", ".ts", ".tsx"}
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


def long_functions(text: str, limit: int) -> list[tuple[str, int, int]]:
    out: list[tuple[str, int, int]] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n = (node.end_lineno or node.lineno) - node.lineno + 1
            if n > limit:
                out.append((node.name, node.lineno, n))
    return out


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

    problems = ruff_settings(app_dir, code)
    exempt_files: list[str] = []
    line_exempts = 0
    for f in files_of(app_dir):
        if matches(f, code["generated"]):
            continue
        text = Path(f).read_text("utf8")
        line_exempts += len(LINE_EXEMPT.findall(text))
        if any(EXEMPT.search(line) for line in text.splitlines()[:EXEMPT_HEAD]):
            exempt_files.append(f)
            continue
        is_test = matches(f, code["test_paths"])
        limit = code["test_file_lines"] if is_test else code["source_file_lines"]
        n = len(text.splitlines())
        if n > limit:
            problems.append(f"{f}: {n} 行（上限 {limit}）")
        if f.endswith(".py"):
            for name, line, size in long_functions(text, code["function_lines"]):
                problems.append(f"{f}:{line}: 関数 {name} が {size} 行（上限 {code['function_lines']}）")

    print(f"{app}: 頭で外したファイル {len(exempt_files)}、行ごとに外したところ {line_exempts}")
    for f in exempt_files:
        print(f"  外したファイル：{f}")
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
