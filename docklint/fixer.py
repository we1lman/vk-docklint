from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from typing import List, Tuple

from docklint.rules import Issue


@dataclass
class Fix:
    rule_id: str
    line: int
    description: str


def _shell_to_exec_form(keyword: str, line: str) -> str:
    """Конвертирует shell-форму CMD/ENTRYPOINT в exec-форму."""
    pattern = re.compile(r"^(\s*" + keyword + r")\s+(.+)$", re.IGNORECASE)
    m = pattern.match(line)
    if not m:
        return line
    prefix = m.group(1)
    args_str = m.group(2).strip()
    if args_str.startswith("["):
        return line  # уже exec-форма
    try:
        parts = shlex.split(args_str)
    except ValueError:
        # если shlex не справился, сплитим вручную
        parts = args_str.split()
    json_arr = "[" + ", ".join('"' + p + '"' for p in parts) + "]"
    return prefix + " " + json_arr


def apply_fixes(content: str, issues: List[Issue]) -> Tuple[str, List[Fix]]:
    """Применяет автоисправления. Возвращает (исправленный текст, список фиксов)."""
    fixable = [i for i in issues if i.auto_fixable]
    if not fixable:
        return content, []

    lines = content.split("\n")
    applied: List[Fix] = []

    # группируем по строкам
    by_line: dict = {}
    for issue in fixable:
        by_line.setdefault(issue.line, []).append(issue)

    # обрабатываем снизу вверх, чтобы не сбились номера строк
    for line_no in sorted(by_line.keys(), reverse=True):
        idx = line_no - 1
        if idx < 0 or idx >= len(lines):
            continue
        original_line = lines[idx]

        for issue in by_line[line_no]:
            if issue.rule_id == "DL004":
                # ADD -> COPY
                new_line = re.sub(r"^\s*ADD\b", lambda m: m.group(0).replace("ADD", "COPY"), lines[idx], count=1, flags=re.IGNORECASE)
                if new_line != lines[idx]:
                    lines[idx] = new_line
                    applied.append(Fix(issue.rule_id, line_no, "Replaced ADD with COPY"))

            elif issue.rule_id == "DL008":
                # убираем apt-get upgrade
                line = lines[idx]
                # если вся строка - apt-get upgrade, комментируем
                new_line = re.sub(
                    r"&&\s*apt-get\s+(upgrade|dist-upgrade)\s*", "", line
                )
                if new_line == line:
                    new_line = re.sub(
                        r"apt-get\s+(upgrade|dist-upgrade)\s*&&\s*", "", line
                    )
                if new_line == line:
                    new_line = re.sub(
                        r"apt-get\s+(upgrade|dist-upgrade)", "# apt-get upgrade removed by docklint", line
                    )
                if new_line != line:
                    lines[idx] = new_line
                    applied.append(Fix(issue.rule_id, line_no, "Removed apt-get upgrade"))

            elif issue.rule_id == "DL009":
                # добавляем --no-install-recommends
                line = lines[idx]
                new_line = re.sub(
                    r"(apt-get\s+(?:-\S+\s+)*install)\b",
                    r"\1 --no-install-recommends",
                    line,
                    count=1,
                )
                if new_line != line:
                    lines[idx] = new_line
                    applied.append(Fix(issue.rule_id, line_no, "Added --no-install-recommends"))

            elif issue.rule_id == "DL013":
                # добавляем очистку apt кэша
                end_idx = idx
                while end_idx < len(lines) - 1 and lines[end_idx].rstrip().endswith("\\"):
                    end_idx += 1
                last_line = lines[end_idx].rstrip()
                lines[end_idx] = last_line + " \\\n    && rm -rf /var/lib/apt/lists/*"
                applied.append(Fix(issue.rule_id, line_no, "Added apt cache cleanup"))

            elif issue.rule_id == "DL014":
                # shell -> exec форма
                line = lines[idx]
                for kw in ("CMD", "ENTRYPOINT"):
                    if re.match(r"\s*" + kw + r"\b", line, re.IGNORECASE):
                        new_line = _shell_to_exec_form(kw, line)
                        if new_line != line:
                            lines[idx] = new_line
                            applied.append(Fix(issue.rule_id, line_no,
                                               f"Converted {kw} to exec form"))
                        break

    return "\n".join(lines), applied
