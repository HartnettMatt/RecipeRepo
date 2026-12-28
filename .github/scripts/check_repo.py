#!/usr/bin/env python3
"""Checks run by .github/workflows/validate.yml on every pull request.

    check_repo.py files   --base REF
    check_repo.py recipes --base REF --cook "COMMAND"

`files` looks at every file in the checked-out commit for symlinks, files over
10 MB, file types the collection does not use, names that differ only by
letter case, and names Windows cannot store.

`recipes` runs `cook doctor validate --strict` (COMMAND is how to start `cook`)
and adds two checks the validator misses: a `{` that is never closed, and
frontmatter that is opened with `---` but never closed.

A problem in a file this pull request adds or changes (compared with REF) is
an error and fails the check. A problem in a file it leaves alone is printed
as a warning only, so an old problem never blocks an unrelated change.

Only the Python standard library is used, so this runs on any runner.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import unicodedata
from dataclasses import dataclass

MAX_BYTES = 10 * 1024 * 1024  # 10 MB

# Pictures CookCLI shows next to recipes. HEIC is left out on purpose: the
# CookCLI web server skips it because browsers cannot display it.
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
CONTENT_EXTENSIONS = {".cook", ".menu", ".conf", ".md"} | IMAGE_EXTENSIONS
# Repository metadata.
METADATA_NAMES = {".gitignore", ".gitattributes", ".gitkeep"}
ROOT_METADATA = {"LICENSE"}
GITHUB_DIR_EXTENSIONS = {".yml", ".yaml", ".md", ".py"}
GITHUB_DIR_NAMES = {"CODEOWNERS"}

WINDOWS_FORBIDDEN_CHARS = set('<>:"\\|?*') | {chr(c) for c in range(32)}
WINDOWS_RESERVED_NAMES = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)

ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@dataclass
class Problem:
    path: str
    message: str
    blocking: bool
    line: int | None = None


# --------------------------------------------------------------------------
# Git helpers


def git(*args: str) -> bytes:
    result = subprocess.run(["git", *args], capture_output=True)
    if result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{result.stderr.decode(errors='replace')}")
    return result.stdout


def split_z(data: bytes) -> list[str]:
    return [p.decode("utf-8", "surrogateescape") for p in data.split(b"\0") if p]


def changed_paths(base: str) -> set[str]:
    """Paths the pull request adds, modifies or turns into another kind of file."""
    git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    return set(split_z(git("diff", "--no-renames", "--name-only", "-z", "--diff-filter=d", base, "HEAD")))


def tree_paths(ref: str) -> list[str]:
    return split_z(git("ls-tree", "-r", "--name-only", "-z", "--full-tree", ref))


def tree_entries(ref: str) -> list[tuple[str, str, int | None, str]]:
    """(mode, type, size, path) for every file in `ref`."""
    entries = []
    for record in git("ls-tree", "-r", "-l", "-z", "--full-tree", ref).split(b"\0"):
        if not record:
            continue
        meta, raw_path = record.split(b"\t", 1)
        mode, kind, _object, size = meta.decode().split()
        entries.append((mode, kind, None if size == "-" else int(size), raw_path.decode("utf-8", "surrogateescape")))
    return entries


def fold(name: str) -> str:
    """How a case-insensitive file system (Windows, macOS) sees a name."""
    return unicodedata.normalize("NFC", name).casefold()


# --------------------------------------------------------------------------
# files


def allowed_type(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    extension = os.path.splitext(name)[1].lower()
    if parts[0] == ".github":
        return name in GITHUB_DIR_NAMES or extension in GITHUB_DIR_EXTENSIONS
    if name in METADATA_NAMES or path in ROOT_METADATA:
        return True
    return extension in CONTENT_EXTENSIONS


def windows_name_problem(component: str) -> str | None:
    bad = sorted({c for c in component if c in WINDOWS_FORBIDDEN_CHARS})
    if bad:
        shown = " ".join(repr(c) if c.isprintable() else f"U+{ord(c):04X}" for c in bad)
        return f'"{printable(component)}" contains characters Windows does not allow in names: {shown}'
    if component.split(".")[0].upper() in WINDOWS_RESERVED_NAMES:
        return f'"{component}" is a name Windows reserves for devices'
    if component.endswith((" ", ".")):
        return f'"{component}" ends with a space or a dot, which Windows drops'
    return None


def check_files(base: str) -> list[Problem]:
    changed = changed_paths(base)
    problems: list[Problem] = []

    for mode, kind, size, path in tree_entries("HEAD"):
        blocking = path in changed
        if mode == "120000":
            problems.append(Problem(path, "is a symbolic link; add the real file instead", blocking))
            continue
        if kind != "blob":
            problems.append(Problem(path, "is a Git submodule, which this collection does not use", blocking))
            continue
        if size is not None and size > MAX_BYTES:
            problems.append(Problem(
                path, f"is {size / 1024 / 1024:.1f} MB; files must be 10 MB or smaller (shrink the picture)", blocking))
        if not allowed_type(path):
            problems.append(Problem(
                path,
                "is not a file type this collection uses (recipes .cook, menus .menu, "
                "pictures .jpg .jpeg .png .webp .gif .avif, settings .conf, notes .md)",
                blocking,
            ))
        for component in path.split("/"):
            reason = windows_name_problem(component)
            if reason:
                problems.append(Problem(path, reason, blocking))
                break

    problems.extend(case_clashes(base, tree_paths("HEAD")))
    return problems


def case_clashes(base: str, paths: list[str]) -> list[Problem]:
    """Files or folders whose names are the same apart from letter case."""
    by_fold: dict[str, set[str]] = {}
    for path in paths:
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            by_fold.setdefault(fold(prefix), set()).add(prefix)

    clashing = {key for key, names in by_fold.items() if len(names) > 1}
    base_prefixes = set()
    for path in tree_paths(base):
        parts = path.split("/")
        base_prefixes.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))

    problems = []
    for key in sorted(clashing):
        names = sorted(by_fold[key])
        parent = next(iter(names)).rpartition("/")[0]
        if parent and fold(parent) in clashing:
            continue  # the folder above already clashes; report that once
        # Blame the names this pull request adds; a clash already on main is
        # a warning on every name in it.
        added = [name for name in names if name not in base_prefixes]
        listed = ", ".join(f'"{printable(n)}"' for n in names)
        for name in added or names:
            problems.append(Problem(
                name,
                f"names differ only by letter case: {listed}. Windows and Mac computers "
                "treat these as the same file; rename one",
                bool(added),
            ))
    return problems


# --------------------------------------------------------------------------
# recipes


def check_recipes(base: str, cook: str) -> list[Problem]:
    changed = {fold(p) for p in changed_paths(base)}
    problems = run_validator(shlex.split(cook), changed)
    problems.extend(lint_recipes(changed))
    return problems


def run_validator(cook: list[str], changed: set[str]) -> list[Problem]:
    command = [*cook, "doctor", "validate", "--strict"]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    stdout = ANSI_ESCAPE.sub("", result.stdout)
    stderr = ANSI_ESCAPE.sub("", result.stderr)

    group("cook doctor validate output")
    print(f"$ {shlex.join(command)}\n{stdout}{stderr}exit code {result.returncode}")
    endgroup()

    findings, summary = parse_validator(stdout)

    # `cook doctor validate` exits 0 even with errors unless --strict is given,
    # and --strict covers the whole collection, so its exit code alone cannot
    # tell new problems from old ones. Every finding has to be tied to a file;
    # if the output cannot be read that way, fail rather than pass by mistake.
    def unreadable(reason: str) -> list[Problem]:
        return [Problem("(cook doctor validate)", f"{reason}; see the output above", True)]

    if result.returncode not in (0, 1):
        return unreadable(f"the validator stopped with exit code {result.returncode}")
    if summary.get("scanned") is None:
        return unreadable("the validator did not print its summary")
    if any(f.path == "" for f in findings):
        return unreadable("the validator reported a problem without naming a file")
    counted = (summary.get("errors", 0), summary.get("warnings", 0))
    found = (sum(f.blocking for f in findings), sum(not f.blocking for f in findings))
    if counted != found:
        return unreadable(f"the summary counts {counted} errors and warnings but {found} were read")
    if (result.returncode == 1) != bool(findings):
        return unreadable(f"exit code {result.returncode} does not match {len(findings)} reported problems")

    # Errors and warnings from the validator both fail a changed file: a
    # warning such as "Invalid YAML frontmatter" means part of the recipe is
    # silently ignored.
    return [Problem(f.path, f.message, fold(f.path) in changed, f.line) for f in findings]


def parse_validator(text: str) -> tuple[list[Problem], dict[str, int]]:
    """Read findings out of `cook doctor validate` output (CookCLI 0.44.0).

    The output is a block per file, opened by a "📄 path" line, holding
    "Error: ..." / "Warning: ..." lines (each followed by a source excerpt
    whose lines start "N │") or "❌ ..." lines, then a summary. `blocking`
    marks errors here, so the totals can be compared with the summary.
    """
    findings: list[Problem] = []
    summary: dict[str, int] = {}
    current = ""
    in_summary = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("=== Validation Summary"):
            in_summary = True
            continue
        if in_summary:
            if m := re.match(r"Total recipes scanned:\s*(\d+)", line):
                summary["scanned"] = int(m[1])
            elif m := re.match(r"❌\s*(\d+) error", line):
                summary["errors"] = int(m[1])
            elif m := re.match(r"⚠\S*\s*(\d+) warning", line):
                summary["warnings"] = int(m[1])
            continue
        if line.startswith("==="):
            current = ""
            continue
        if line.startswith("📄"):
            current = line.removeprefix("📄").strip()
            continue
        if m := re.match(r"(?:❌\s*)?(Error|Warning):\s*(.*)", line):
            findings.append(Problem(current, m[2], m[1] == "Error"))
        elif line.startswith("❌"):
            findings.append(Problem(current, line.removeprefix("❌").strip(), True))
        elif line.startswith("⚠"):
            findings.append(Problem(current, re.sub(r"^⚠\S*\s*", "", line), False))
        elif (m := re.match(r"(\d+) │", line)) and findings and findings[-1].line is None:
            findings[-1].line = int(m[1])
    return findings, summary


UNCLOSED_COMPONENT = re.compile(r"[@#~][^@#~{}]*\{[^}]*$")


def lint_recipes(changed: set[str]) -> list[Problem]:
    """Mistakes that `cook doctor validate` 0.44.0 accepts without a word."""
    problems = []
    for path in tree_paths("HEAD"):
        if not path.endswith((".cook", ".menu")) or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8-sig") as handle:
                lines = handle.read().splitlines()
        except UnicodeDecodeError:
            continue  # the validator reports files that are not UTF-8
        blocking = fold(path) in changed

        start = 0
        if lines and lines[0].strip() == "---":
            closing = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
            if closing is None:
                problems.append(Problem(
                    path, "the frontmatter opened with --- on line 1 is never closed with another --- line",
                    blocking, 1))
                continue
            start = closing + 1

        in_block_comment = False
        for number, line in enumerate(lines[start:], start + 1):
            text, in_block_comment = strip_comments(line, in_block_comment)
            if m := UNCLOSED_COMPONENT.search(text):
                problems.append(Problem(
                    path,
                    f'"{m[0].strip()[:40]}" opens a {{ that is never closed with }}, '
                    "so the amount is shown as plain text",
                    blocking, number))
    return problems


def strip_comments(line: str, in_block: bool) -> tuple[str, bool]:
    """Remove [- block -] and -- line comments, as Cooklang does."""
    out = []
    i = 0
    while i < len(line):
        if in_block:
            end = line.find("-]", i)
            if end == -1:
                return "".join(out), True
            i, in_block = end + 2, False
        elif line.startswith("[-", i):
            in_block, i = True, i + 2
        elif line.startswith("--", i):
            break
        else:
            out.append(line[i])
            i += 1
    return "".join(out), in_block


# --------------------------------------------------------------------------
# Reporting


IN_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"


def printable(text: str) -> str:
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def group(title: str) -> None:
    if IN_ACTIONS:
        print(f"::group::{title}")


def endgroup() -> None:
    if IN_ACTIONS:
        print("::endgroup::")


def escape(value: str, prop: bool = False) -> str:
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        value = value.replace(":", "%3A").replace(",", "%2C")
    return value


def report(title: str, problems: list[Problem]) -> int:
    blocking = [p for p in problems if p.blocking]
    older = [p for p in problems if not p.blocking]

    print(f"\n{title}")
    for heading, items in (("Must fix (files this pull request changes):", blocking),
                           ("Older files, not blocking:", older)):
        if items:
            print(heading)
            for p in items:
                where = f"{printable(p.path)}" + (f" line {p.line}" if p.line else "")
                print(f"  - {where}: {printable(p.message)}")
    if not problems:
        print("No problems found.")

    if IN_ACTIONS:
        for p in problems:
            level = "error" if p.blocking else "warning"
            props = f"file={escape(printable(p.path), True)}" + (f",line={p.line}" if p.line else "")
            print(f"::{level} {props},title={escape(title, True)}::{escape(printable(p.message))}")
        summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_file:
            with open(summary_file, "a", encoding="utf-8") as out:
                out.write(markdown_summary(title, blocking, older))

    return 1 if blocking else 0


def markdown_summary(title: str, blocking: list[Problem], older: list[Problem]) -> str:
    def cell(text: str) -> str:
        return printable(text).replace("|", "\\|").replace("\n", " ")

    lines = [f"### {title}", ""]
    if not blocking and not older:
        lines += ["✅ No problems found.", ""]
    for heading, items in (("❌ Must fix: files this pull request changes", blocking),
                           ("⚠️ Older files: not blocking this pull request", older)):
        if items:
            lines += [f"**{heading}**", "", "| File | Line | Problem |", "| --- | --- | --- |"]
            lines += [f"| `{cell(p.path)}` | {p.line or ''} | {cell(p.message)} |" for p in items]
            lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    files = sub.add_parser("files", help="check file names, types and sizes")
    files.add_argument("--base", required=True, help="commit the pull request is compared with")
    recipes = sub.add_parser("recipes", help="check recipes with cook doctor validate")
    recipes.add_argument("--base", required=True, help="commit the pull request is compared with")
    recipes.add_argument("--cook", required=True, help="command that runs cook, e.g. 'docker run ... cook'")
    args = parser.parse_args()

    if args.command == "files":
        return report("File checks", check_files(args.base))
    return report("Recipe checks", check_recipes(args.base, args.cook))


if __name__ == "__main__":
    sys.exit(main())
