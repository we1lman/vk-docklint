from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Type

from docklint.parser import Instruction


class Severity(Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class Issue:
    rule_id: str
    severity: Severity
    line: int
    message: str
    suggestion: str = ""
    auto_fixable: bool = False



class Rule(ABC):
    id: str = ""
    name: str = ""
    severity: Severity = Severity.INFO
    description: str = ""

    @abstractmethod
    def check(self, instructions: List[Instruction]) -> List[Issue]:
        ...

    def fix(self, line: str, issue: Issue) -> Optional[str]:
        return None



class DL001(Rule):
    id = "DL001"
    name = "pin-image-version"
    severity = Severity.WARNING
    description = "FROM should use a specific tag, not 'latest' or no tag."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "FROM":
                continue
            image = instr.arguments.split()[0] if instr.arguments.split() else ""
            # Ignore scratch
            if image.lower() == "scratch":
                continue
            # обработка флагов типа --platform
            if image.startswith("--"):
                parts = instr.arguments.split()
                image = ""
                for i, p in enumerate(parts):
                    if not p.startswith("--") and (i == 0 or not parts[i - 1].startswith("--") or "=" in parts[i - 1]):
                        image = p
                        break
                    if p.startswith("--") and "=" not in p:
                        continue
                # первый токен без флага
                for p in parts:
                    if not p.startswith("--"):
                        image = p
                        break
            if not image:
                continue
            # пропускаем переменные
            if image.startswith("$"):
                continue
            # проверяем тег
            if ":" not in image:
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    f"Image '{image}' has no tag -defaults to 'latest'.",
                    "Pin to a specific version, e.g. 'python:3.11-slim'.",
                ))
            elif image.endswith(":latest"):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    f"Image '{image}' uses the 'latest' tag.",
                    "Pin to a specific version.",
                ))
        return issues


class DL002(Rule):
    id = "DL002"
    name = "no-root-user"
    severity = Severity.ERROR
    description = "Last USER should not be root (or missing entirely)."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        if not instructions:
            return []
        last_stage = max(i.stage_index for i in instructions)
        last_stage_instrs = [i for i in instructions if i.stage_index == last_stage]
        user_instrs = [i for i in last_stage_instrs if i.instruction == "USER"]
        if not user_instrs:
            # No USER at all -report on the last instruction
            last = last_stage_instrs[-1] if last_stage_instrs else instructions[-1]
            return [Issue(
                self.id, self.severity, last.line,
                "No USER instruction -container will run as root.",
                "Add 'USER <non-root>' before CMD/ENTRYPOINT.",
            )]
        last_user = user_instrs[-1]
        user_val = last_user.arguments.strip().split(":")[0].lower()
        if user_val in ("root", "0"):
            return [Issue(
                self.id, self.severity, last_user.line,
                "Last USER is root.",
                "Switch to a non-root user.",
            )]
        return []


class DL003(Rule):
    id = "DL003"
    name = "no-sudo"
    severity = Severity.ERROR
    description = "Do not use sudo in RUN."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            # ищем sudo
            if re.search(r"\bsudo\b", instr.arguments):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "sudo found in RUN instruction.",
                    "Remove sudo -RUN already executes as the current USER (default root).",
                ))
        return issues


class DL004(Rule):
    id = "DL004"
    name = "use-copy-not-add"
    severity = Severity.WARNING
    description = "Use COPY instead of ADD for local files."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "ADD":
                continue
            args = instr.arguments
            # ADD допустим для архивов и URL
            if re.search(r"https?://", args):
                continue
            if re.search(r"\.(tar|tar\.gz|tar\.bz2|tar\.xz|tgz)(\s|$)", args, re.IGNORECASE):
                continue
            issues.append(Issue(
                self.id, self.severity, instr.line,
                "ADD used for local files -prefer COPY.",
                "Replace ADD with COPY.",
                auto_fixable=True,
            ))
        return issues


class DL005(Rule):
    id = "DL005"
    name = "no-curl-pipe-shell"
    severity = Severity.ERROR
    description = "Do not pipe curl/wget to shell."

    _PATTERN = re.compile(
        r"(curl|wget)\s+.*\|\s*(sh|bash|zsh|dash|python|perl)",
        re.IGNORECASE,
    )

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if self._PATTERN.search(instr.arguments):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "Piping curl/wget output to a shell is insecure.",
                    "Download the script first, verify it, then execute.",
                ))
        return issues


class DL006(Rule):
    id = "DL006"
    name = "no-secrets-in-env"
    severity = Severity.ERROR
    description = "Do not store secrets in ENV."

    _SECRETS_RE = re.compile(
        r"\b(PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|ACCESS_KEY|SECRET_KEY)\b",
        re.IGNORECASE,
    )

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "ENV":
                continue
            if self._SECRETS_RE.search(instr.arguments):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "Possible secret stored in ENV.",
                    "Use Docker secrets or build-time --secret mount instead.",
                ))
        return issues


class DL007(Rule):
    id = "DL007"
    name = "no-expose-ssh"
    severity = Severity.WARNING
    description = "Do not EXPOSE port 22 (SSH)."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "EXPOSE":
                continue
            ports = re.findall(r"\b22\b", instr.arguments)
            if ports:
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "Port 22 (SSH) is exposed.",
                    "Do not run SSH inside containers -use 'docker exec' instead.",
                ))
        return issues


class DL008(Rule):
    id = "DL008"
    name = "no-apt-upgrade"
    severity = Severity.WARNING
    description = "Do not use apt-get upgrade/dist-upgrade."

    _PATTERN = re.compile(r"apt-get\s+(upgrade|dist-upgrade)", re.IGNORECASE)

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if self._PATTERN.search(instr.arguments):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "apt-get upgrade/dist-upgrade found.",
                    "Remove apt-get upgrade -pin package versions instead.",
                    auto_fixable=True,
                ))
        return issues


class DL009(Rule):
    id = "DL009"
    name = "apt-no-install-recommends"
    severity = Severity.WARNING
    description = "Use --no-install-recommends with apt-get install."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if "apt-get install" in instr.arguments.lower() or "apt-get -y install" in instr.arguments.lower():
                if "--no-install-recommends" not in instr.arguments:
                    issues.append(Issue(
                        self.id, self.severity, instr.line,
                        "apt-get install without --no-install-recommends.",
                        "Add --no-install-recommends to reduce image size.",
                        auto_fixable=True,
                    ))
        return issues


class DL010(Rule):
    id = "DL010"
    name = "require-healthcheck"
    severity = Severity.INFO
    description = "Use HEALTHCHECK instruction."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        has_hc = any(i.instruction == "HEALTHCHECK" for i in instructions)
        if not has_hc and instructions:
            last = instructions[-1]
            return [Issue(
                self.id, self.severity, last.line,
                "No HEALTHCHECK instruction found.",
                "Add HEALTHCHECK to enable container health monitoring.",
            )]
        return []


class DL011(Rule):
    id = "DL011"
    name = "pid1-init"
    severity = Severity.INFO
    description = "Do not run as PID 1 without proper init."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        has_entrypoint = any(i.instruction == "ENTRYPOINT" for i in instructions)
        cmd_instrs = [i for i in instructions if i.instruction == "CMD"]
        if not has_entrypoint and cmd_instrs:
            last_cmd = cmd_instrs[-1]
            args = last_cmd.arguments.strip()
            # shell-форма: не начинается с [
            if not args.startswith("["):
                return [Issue(
                    self.id, self.severity, last_cmd.line,
                    "CMD uses shell form without ENTRYPOINT -process runs as PID 1 via /bin/sh.",
                    "Use exec form CMD [\"...\"] or add tini/dumb-init as ENTRYPOINT.",
                )]
        return []



class DL012(Rule):
    id = "DL012"
    name = "pin-apt-versions"
    severity = Severity.INFO
    description = "Pin versions in apt-get install."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if "apt-get" not in instr.arguments.lower():
                continue
            # находим apt-get install
            m = re.search(r"apt-get\s+(?:-\S+\s+)*install\s+(?:-\S+\s+)*(.*?)(?:&&|$|\|)", instr.arguments, re.DOTALL)
            if not m:
                continue
            pkgs_str = m.group(1).strip()
            # разделяем на пакеты
            pkgs = [p.strip() for p in re.split(r"\s+", pkgs_str)
                     if p.strip() and not p.startswith("-") and not p.startswith("\\")]
            for pkg in pkgs:
                if "=" not in pkg and pkg not in ("&&", "||", "|", "\\"):
                    issues.append(Issue(
                        self.id, self.severity, instr.line,
                        f"Package '{pkg}' is not version-pinned.",
                        f"Pin version, e.g. '{pkg}=1.2.3*'.",
                    ))
                    break  # достаточно одного предупреждения на RUN
        return issues


class DL013(Rule):
    id = "DL013"
    name = "clean-apt-cache"
    severity = Severity.WARNING
    description = "Clean apt cache in the same RUN layer."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if "apt-get install" not in instr.arguments.lower() and "apt-get -y install" not in instr.arguments.lower():
                continue
            if "rm -rf /var/lib/apt/lists" not in instr.arguments:
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "apt-get install without cleaning apt cache in same layer.",
                    "Add '&& rm -rf /var/lib/apt/lists/*' to the same RUN.",
                    auto_fixable=True,
                ))
        return issues


class DL014(Rule):
    id = "DL014"
    name = "exec-form-cmd-entrypoint"
    severity = Severity.WARNING
    description = "Use exec form (JSON) for CMD and ENTRYPOINT."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction not in ("CMD", "ENTRYPOINT"):
                continue
            args = instr.arguments.strip()
            if not args.startswith("["):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    f"{instr.instruction} uses shell form.",
                    "Use exec form: [\"executable\", \"arg1\", ...].",
                    auto_fixable=True,
                ))
        return issues


class DL015(Rule):
    id = "DL015"
    name = "multiple-cmd"
    severity = Severity.ERROR
    description = "Multiple CMD instructions -only last one takes effect."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        # по стейджам
        stages: dict = {}
        for instr in instructions:
            if instr.instruction == "CMD":
                stages.setdefault(instr.stage_index, []).append(instr)
        for stage_idx, cmds in stages.items():
            if len(cmds) > 1:
                for c in cmds[:-1]:
                    issues.append(Issue(
                        self.id, self.severity, c.line,
                        "Multiple CMD instructions -only the last one will take effect.",
                        "Remove duplicate CMD.",
                    ))
        return issues


class DL016(Rule):
    id = "DL016"
    name = "multiple-entrypoint"
    severity = Severity.ERROR
    description = "Multiple ENTRYPOINT instructions -only last one takes effect."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        stages: dict = {}
        for instr in instructions:
            if instr.instruction == "ENTRYPOINT":
                stages.setdefault(instr.stage_index, []).append(instr)
        for stage_idx, eps in stages.items():
            if len(eps) > 1:
                for e in eps[:-1]:
                    issues.append(Issue(
                        self.id, self.severity, e.line,
                        "Multiple ENTRYPOINT instructions -only the last one will take effect.",
                        "Remove duplicate ENTRYPOINT.",
                    ))
        return issues


class DL017(Rule):
    id = "DL017"
    name = "workdir-absolute"
    severity = Severity.WARNING
    description = "WORKDIR should use absolute path."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "WORKDIR":
                continue
            path = instr.arguments.strip()
            if not path.startswith("/") and not path.startswith("$"):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    f"WORKDIR '{path}' is not an absolute path.",
                    "Use an absolute path, e.g. '/app'.",
                ))
        return issues


class DL018(Rule):
    id = "DL018"
    name = "workdir-before-copy"
    severity = Severity.INFO
    description = "WORKDIR should be set before COPY/ADD/RUN."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        # по стейджам: первый COPY/ADD/RUN должен быть после WORKDIR
        stages: dict = {}
        for instr in instructions:
            stages.setdefault(instr.stage_index, []).append(instr)

        for stage_idx, stage_instrs in stages.items():
            has_workdir_before = False
            for instr in stage_instrs:
                if instr.instruction == "WORKDIR":
                    has_workdir_before = True
                    break
                if instr.instruction in ("COPY", "ADD", "RUN"):
                    issues.append(Issue(
                        self.id, self.severity, instr.line,
                        f"{instr.instruction} used before WORKDIR is set.",
                        "Set WORKDIR before COPY/ADD/RUN.",
                    ))
                    break
        return issues


class DL019(Rule):
    id = "DL019"
    name = "use-multi-stage"
    severity = Severity.INFO
    description = "Consider multi-stage build to reduce image size."

    _SKIP = {"scratch", "alpine", "busybox"}

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        froms = [i for i in instructions if i.instruction == "FROM"]
        if len(froms) != 1:
            return []
        image = froms[0].arguments.split()[0].lower() if froms[0].arguments.split() else ""
        base = image.split(":")[0].split("/")[-1]
        if base in self._SKIP or "distroless" in image:
            return []
        return [Issue(
            self.id, self.severity, froms[0].line,
            "Single-stage build -consider multi-stage to reduce image size.",
            "Use a builder stage and copy only artifacts to a minimal final image.",
        )]


class DL020(Rule):
    id = "DL020"
    name = "copy-chown"
    severity = Severity.INFO
    description = "COPY --chown is preferred over RUN chown."

    def check(self, instructions: List[Instruction]) -> List[Issue]:
        issues: List[Issue] = []
        for instr in instructions:
            if instr.instruction != "RUN":
                continue
            if re.search(r"\bchown\b", instr.arguments):
                issues.append(Issue(
                    self.id, self.severity, instr.line,
                    "RUN chown found -prefer COPY --chown to avoid extra layer.",
                    "Use 'COPY --chown=user:group ...' instead of a separate RUN chown.",
                ))
        return issues



ALL_RULES: List[Type[Rule]] = [
    DL001, DL002, DL003, DL004, DL005, DL006, DL007, DL008, DL009,
    DL010, DL011, DL012, DL013, DL014, DL015, DL016, DL017, DL018,
    DL019, DL020,
]


def get_rules(disable: Optional[List[str]] = None) -> List[Rule]:
    skip = {d.upper() for d in (disable or [])}
    return [cls() for cls in ALL_RULES if cls.id not in skip]
