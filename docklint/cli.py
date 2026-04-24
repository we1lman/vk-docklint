from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List

from docklint import __version__
from docklint.linter import lint
from docklint.fixer import apply_fixes
from docklint.rules import Severity



def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


_COLOR = _supports_color()

_RESET = "\033[0m" if _COLOR else ""
_RED = "\033[91m" if _COLOR else ""
_YELLOW = "\033[93m" if _COLOR else ""
_CYAN = "\033[96m" if _COLOR else ""
_BOLD = "\033[1m" if _COLOR else ""
_GREEN = "\033[92m" if _COLOR else ""

_SEV_COLOR = {
    Severity.ERROR: _RED,
    Severity.WARNING: _YELLOW,
    Severity.INFO: _CYAN,
}



_DOCKERFILE_NAMES = {"Dockerfile", "dockerfile"}
_DOCKERFILE_EXTS = {".dockerfile"}


def _is_dockerfile(path: str) -> bool:
    base = os.path.basename(path)
    if base in _DOCKERFILE_NAMES:
        return True
    _, ext = os.path.splitext(base)
    if ext.lower() in _DOCKERFILE_EXTS:
        return True
    if base.lower().startswith("dockerfile"):
        return True
    return False


def _find_dockerfiles(path: str) -> List[str]:
    if os.path.isfile(path):
        return [path]
    found = []
    for root, _dirs, files in os.walk(path):
        for f in files:
            full = os.path.join(root, f)
            if _is_dockerfile(f):
                found.append(full)
    found.sort()
    return found



def _format_text(path: str, issues, severity_filter=None) -> str:
    lines = []
    filtered = _filter_severity(issues, severity_filter)
    if not filtered:
        lines.append(f"{_GREEN}✓{_RESET} {path}: no issues found")
        return "\n".join(lines)
    lines.append(f"{_BOLD}{path}{_RESET}")
    for iss in filtered:
        sev = iss.severity
        color = _SEV_COLOR.get(sev, "")
        fix_mark = " [auto-fixable]" if iss.auto_fixable else ""
        lines.append(
            f"  {color}{sev.value:7s}{_RESET}  "
            f"line {iss.line:>4d}  "
            f"{_BOLD}{iss.rule_id}{_RESET}  "
            f"{iss.message}{fix_mark}"
        )
        if iss.suggestion:
            lines.append(f"           → {iss.suggestion}")
    return "\n".join(lines)


def _format_json(path: str, issues, severity_filter=None) -> dict:
    filtered = _filter_severity(issues, severity_filter)
    return {
        "file": path,
        "issues": [
            {
                "rule_id": i.rule_id,
                "severity": i.severity.value,
                "line": i.line,
                "message": i.message,
                "suggestion": i.suggestion,
                "auto_fixable": i.auto_fixable,
            }
            for i in filtered
        ],
    }


def _filter_severity(issues, severity_filter):
    if not severity_filter:
        return issues
    allowed = {s.upper() for s in severity_filter}
    return [i for i in issues if i.severity.value in allowed]



def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="docklint",
        description="Dockerfile linter with security and best-practice checks.",
    )
    parser.add_argument("path", help="Dockerfile or directory to lint")
    parser.add_argument("--fix", action="store_true", help="Auto-fix and show diff")
    parser.add_argument(
        "--severity",
        nargs="*",
        metavar="LEVEL",
        help="Filter by severity: ERROR, WARNING, INFO",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        dest="fmt",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--disable",
        default="",
        help="Comma-separated rule IDs to disable, e.g. DL001,DL002",
    )
    parser.add_argument("--version", action="version", version=f"docklint {__version__}")

    args = parser.parse_args(argv)

    disable = [r.strip().upper() for r in args.disable.split(",") if r.strip()] if args.disable else []
    severity_filter = args.severity

    files = _find_dockerfiles(args.path)
    if not files:
        print(f"No Dockerfiles found at '{args.path}'", file=sys.stderr)
        sys.exit(1)

    all_results = []
    has_error = False
    has_warning = False

    for fpath in files:
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()

        issues = lint(content, disable=disable)

        if args.fix:
            fixed_content, applied = apply_fixes(content, issues)
            if applied:
                # Show diff
                print(f"{_BOLD}--- {fpath} (original){_RESET}")
                print(f"{_BOLD}+++ {fpath} (fixed){_RESET}")
                orig_lines = content.split("\n")
                fixed_lines = fixed_content.split("\n")
                max_len = max(len(orig_lines), len(fixed_lines))
                for i in range(max_len):
                    ol = orig_lines[i] if i < len(orig_lines) else ""
                    fl = fixed_lines[i] if i < len(fixed_lines) else ""
                    if ol != fl:
                        print(f"{_RED}- {ol}{_RESET}")
                        print(f"{_GREEN}+ {fl}{_RESET}")
                print()
                for fix in applied:
                    print(f"  Applied {fix.rule_id} at line {fix.line}: {fix.description}")
                # Write back
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(fixed_content)
                print(f"\n{_GREEN}Fixed file written: {fpath}{_RESET}\n")
                # Re-lint after fix
                issues = lint(fixed_content, disable=disable)

        filtered = _filter_severity(issues, severity_filter)
        for iss in filtered:
            if iss.severity == Severity.ERROR:
                has_error = True
            elif iss.severity == Severity.WARNING:
                has_warning = True

        if args.fmt == "json":
            all_results.append(_format_json(fpath, issues, severity_filter))
        else:
            print(_format_text(fpath, issues, severity_filter))
            print()

    if args.fmt == "json":
        print(json.dumps(all_results, indent=2, ensure_ascii=False))

    if has_error:
        sys.exit(1)
    elif has_warning:
        sys.exit(2)
    else:
        sys.exit(0)
