from __future__ import annotations

from typing import List, Optional

from docklint.parser import Instruction, parse
from docklint.rules import Issue, Rule, get_rules


def lint(content: str,
         disable: Optional[List[str]] = None) -> List[Issue]:
    """Проверяет содержимое Dockerfile и возвращает список проблем."""
    instructions = parse(content)
    if not instructions:
        return []

    rules = get_rules(disable=disable)

    # маппинг: строка -> отключённые правила
    inline_disables: dict = {}
    for instr in instructions:
        if instr.inline_disables:
            inline_disables[instr.line] = set(instr.inline_disables)

    issues: List[Issue] = []
    for rule in rules:
        for issue in rule.check(instructions):
            # проверяем inline-отключения
            disabled_at_line = inline_disables.get(issue.line, set())
            if issue.rule_id in disabled_at_line:
                continue
            issues.append(issue)

    # сортируем по номеру строки
    issues.sort(key=lambda i: (i.line, i.rule_id))
    return issues


def lint_file(path: str,
              disable: Optional[List[str]] = None) -> List[Issue]:
    """Читает файл и прогоняет линтер."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    return lint(content, disable=disable)
