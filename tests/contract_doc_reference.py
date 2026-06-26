"""Doc-reference contract (ADR-004) — lightweight staleness guard.

Every repo-relative path a doc names in backticks must actually exist. Catches the
classic "doc references a file/model that was renamed or never built" drift.

    python tests/contract_doc_reference.py README.md architecture/*.md
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# backticked tokens that look like repo paths (have a / and an extension, or a known dir)
PATH_RE = re.compile(r"`([A-Za-z0-9_./-]+\.(?:py|sql|md|yml|csv|jsonl|dbml))`")


def check(doc: Path) -> list[str]:
    text = doc.read_text()
    missing = []
    for m in PATH_RE.findall(text):
        if m.startswith("http"):
            continue
        # exact repo-relative path, OR (for basename references) the file exists somewhere
        if (ROOT / m).exists():
            continue
        basename = Path(m).name
        if any(ROOT.rglob(basename)):
            continue
        missing.append(m)
    return missing


def main(argv) -> int:
    docs = []
    for pat in argv:
        docs.extend(ROOT.glob(pat))
    failures = {}
    for doc in docs:
        miss = check(doc)
        if miss:
            failures[doc.name] = miss
    if failures:
        print("DOC-REFERENCE CONTRACT: FAIL")
        for doc, miss in failures.items():
            print(f"  {doc}: missing {miss}")
        return 1
    print(f"DOC-REFERENCE CONTRACT: PASS ({len(docs)} docs checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["README.md"]))
