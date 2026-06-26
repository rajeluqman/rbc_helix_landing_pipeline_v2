"""Generate architecture/REPO_MAP.md — a derived file->purpose index.

Purpose is the first line of each module/file docstring (or a leading SQL/MD comment),
so the map cannot drift from the code: change a file's intent, change its docstring, and
`--check` (run in CI) fails until REPO_MAP.md is regenerated.

    python scripts/gen_repo_map.py            # write the map
    python scripts/gen_repo_map.py --check    # exit 1 if the map is stale
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "architecture" / "REPO_MAP.md"
SCAN = ["src", "tests", "scripts", "dbt/models"]


def _py_purpose(path: Path) -> str:
    try:
        doc = ast.get_docstring(ast.parse(path.read_text()))
        return doc.splitlines()[0].strip() if doc else ""
    except (SyntaxError, ValueError):
        return ""


def _comment_purpose(path: Path) -> str:
    for line in path.read_text().splitlines():
        s = line.strip()
        if s.startswith("--") or s.startswith("#") or s.startswith("//"):
            return s.lstrip("-#/ ").strip()
        if s:
            break
    return ""


def build() -> str:
    rows = []
    for base in SCAN:
        for path in sorted((ROOT / base).rglob("*")):
            if path.suffix not in (".py", ".sql") or path.name == "__init__.py":
                continue
            rel = path.relative_to(ROOT).as_posix()
            purpose = _py_purpose(path) if path.suffix == ".py" else _comment_purpose(path)
            rows.append(f"| `{rel}` | {purpose} |")
    body = "\n".join(rows)
    return ("# REPO_MAP — generated index (do not edit by hand)\n\n"
            "> Run `python scripts/gen_repo_map.py` to regenerate. CI checks freshness.\n\n"
            "| file | purpose |\n|---|---|\n" + body + "\n")


def main(argv) -> int:
    content = build()
    if "--check" in argv:
        current = OUT.read_text() if OUT.exists() else ""
        if current != content:
            print("REPO_MAP.md is STALE — run `python scripts/gen_repo_map.py`.")
            return 1
        print("REPO_MAP.md is fresh.")
        return 0
    OUT.write_text(content)
    print(f"Wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
