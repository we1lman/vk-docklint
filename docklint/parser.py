from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Set

# все инструкции Dockerfile
KNOWN_INSTRUCTIONS: Set[str] = {
    "FROM", "RUN", "COPY", "ADD", "CMD", "ENTRYPOINT", "ENV", "EXPOSE",
    "WORKDIR", "USER", "HEALTHCHECK", "LABEL", "ARG", "VOLUME", "SHELL",
    "STOPSIGNAL", "ONBUILD", "MAINTAINER",
}

_INSTRUCTION_RE = re.compile(
    r"^(?:ONBUILD\s+)?(" + "|".join(KNOWN_INSTRUCTIONS) + r")\b",
    re.IGNORECASE,
)


@dataclass
class Instruction:
    instruction: str          # ключевое слово, например "RUN"
    arguments: str            # всё после ключевого слова
    line: int                 # номер строки (с 1)
    original: str             # оригинальный текст
    stage_index: int = 0      # индекс стейджа (с 0)
    inline_disables: List[str] = field(default_factory=list)


def _join_continuations(lines: List[str]) -> List[tuple]:
    """Склеивает строки с backslash-продолжением."""
    result: List[tuple] = []
    buf = ""
    start = 1
    for idx, raw in enumerate(lines, 1):
        stripped = raw.rstrip("\n").rstrip("\r")
        if not buf:
            start = idx
        if stripped.endswith("\\"):
            buf += stripped[:-1] + "\n"
        else:
            buf += stripped
            result.append((start, buf))
            buf = ""
    # незавершённая строка в конце
    if buf:
        result.append((start, buf))
    return result


def _extract_inline_disables(text: str) -> List[str]:
    """Достаёт ID правил из комментария # docklint:disable=DL001,DL002."""
    m = re.search(r"#\s*docklint:disable=([A-Za-z0-9_,]+)", text)
    if m:
        return [r.strip().upper() for r in m.group(1).split(",") if r.strip()]
    return []


def parse(content: str) -> List[Instruction]:
    """Парсит содержимое Dockerfile и возвращает список инструкций."""
    if not content or not content.strip():
        return []

    lines = content.split("\n")
    merged = _join_continuations(lines)

    instructions: List[Instruction] = []
    stage_index = -1  # станет 0 при первом FROM

    for start_line, text in merged:
        # пропускаем пустые строки и комментарии
        stripped = text.strip()
        if not stripped or stripped.startswith("#"):
            continue

        m = _INSTRUCTION_RE.match(stripped)
        if not m:
            continue

        keyword = m.group(1).upper()

        # обработка ONBUILD
        is_onbuild = stripped.upper().startswith("ONBUILD")
        if is_onbuild:
            inner = stripped[len("ONBUILD"):].strip()
            m2 = _INSTRUCTION_RE.match(inner)
            if m2:
                keyword = "ONBUILD"
                args = stripped[len("ONBUILD"):].strip()
            else:
                args = inner
        else:
            # аргументы = всё после ключевого слова
            args = stripped[m.end():].strip()

        if keyword == "FROM":
            stage_index += 1

        instr = Instruction(
            instruction=keyword,
            arguments=args,
            line=start_line,
            original=text,
            stage_index=max(stage_index, 0),
            inline_disables=_extract_inline_disables(text),
        )
        instructions.append(instr)

    return instructions
