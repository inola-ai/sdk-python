"""The package must not carry the names of the project it started from, except in the attribution files."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = re.compile(r"jev|typesafe|danger-zone", re.IGNORECASE)
ATTRIBUTION = {"LICENSE", "README.md", "NOTICE", "docs/changelog.md"}


def test_no_foreign_names_outside_attribution() -> None:
    offenders: list[str] = []
    for path in [*ROOT.joinpath("src").rglob("*"), *ROOT.joinpath(".github").rglob("*"), *ROOT.joinpath("tests").rglob("*.py"), ROOT / "pyproject.toml"]:
        if not path.is_file() or path.suffix in {".pyc", ".ambr"} or path.name == "test_naming.py":
            continue
        if path.relative_to(ROOT).as_posix() in ATTRIBUTION:
            continue
        if FORBIDDEN.search(path.read_text(encoding="utf-8", errors="ignore")):
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == []
