from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

# чтобы пакет был доступен для импорта
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docklint.parser import Instruction, parse
from docklint.rules import (
    DL001, DL002, DL003, DL004, DL005, DL006, DL007, DL008,
    DL009, DL010, DL011, DL012, DL013, DL014, DL015, DL016,
    DL017, DL018, DL019, DL020, Severity, get_rules,
)
from docklint.linter import lint
from docklint.fixer import apply_fixes

DOCKERFILES_DIR = os.path.join(os.path.dirname(__file__), "dockerfiles")


def _read(name: str) -> str:
    with open(os.path.join(DOCKERFILES_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


class TestParser(unittest.TestCase):

    def test_empty_file(self):
        self.assertEqual(parse(""), [])
        self.assertEqual(parse("   \n  \n"), [])

    def test_comments_only(self):
        self.assertEqual(parse("# just a comment\n# another"), [])

    def test_simple_from(self):
        instrs = parse("FROM python:3.11-slim\n")
        self.assertEqual(len(instrs), 1)
        self.assertEqual(instrs[0].instruction, "FROM")
        self.assertEqual(instrs[0].arguments, "python:3.11-slim")
        self.assertEqual(instrs[0].line, 1)
        self.assertEqual(instrs[0].stage_index, 0)

    def test_line_continuation(self):
        content = "RUN apt-get update \\\n    && apt-get install -y gcc\n"
        instrs = parse(content)
        self.assertEqual(len(instrs), 1)
        self.assertEqual(instrs[0].instruction, "RUN")
        self.assertIn("apt-get update", instrs[0].arguments)
        self.assertIn("apt-get install", instrs[0].arguments)
        self.assertEqual(instrs[0].line, 1)

    def test_multi_stage(self):
        content = "FROM golang:1.22 AS builder\nRUN go build\nFROM scratch\nCOPY --from=builder /app /app\n"
        instrs = parse(content)
        self.assertEqual(instrs[0].stage_index, 0)
        self.assertEqual(instrs[1].stage_index, 0)
        self.assertEqual(instrs[2].stage_index, 1)
        self.assertEqual(instrs[3].stage_index, 1)

    def test_all_instructions(self):
        content = (
            "FROM alpine:3.19\n"
            "ARG VERSION=1.0\n"
            "LABEL maintainer=\"test\"\n"
            "ENV FOO=bar\n"
            "WORKDIR /app\n"
            "RUN echo hello\n"
            "COPY . .\n"
            "ADD file.tar.gz /app/\n"
            "EXPOSE 8080\n"
            "VOLUME /data\n"
            "USER 1000\n"
            "HEALTHCHECK CMD curl -f http://localhost/\n"
            "SHELL [\"/bin/bash\", \"-c\"]\n"
            "STOPSIGNAL SIGTERM\n"
            "ENTRYPOINT [\"./app\"]\n"
            "CMD [\"--help\"]\n"
        )
        instrs = parse(content)
        types = [i.instruction for i in instrs]
        self.assertIn("FROM", types)
        self.assertIn("ARG", types)
        self.assertIn("LABEL", types)
        self.assertIn("ENV", types)
        self.assertIn("WORKDIR", types)
        self.assertIn("RUN", types)
        self.assertIn("COPY", types)
        self.assertIn("ADD", types)
        self.assertIn("EXPOSE", types)
        self.assertIn("VOLUME", types)
        self.assertIn("USER", types)
        self.assertIn("HEALTHCHECK", types)
        self.assertIn("SHELL", types)
        self.assertIn("STOPSIGNAL", types)
        self.assertIn("ENTRYPOINT", types)
        self.assertIn("CMD", types)

    def test_inline_disable(self):
        content = "FROM ubuntu  # docklint:disable=DL001\n"
        instrs = parse(content)
        self.assertIn("DL001", instrs[0].inline_disables)

    def test_onbuild(self):
        content = "FROM python:3.11\nONBUILD COPY . /app\n"
        instrs = parse(content)
        self.assertEqual(instrs[1].instruction, "ONBUILD")


class TestDL001(unittest.TestCase):
    def test_no_tag(self):
        issues = DL001().check(parse("FROM ubuntu\n"))
        self.assertTrue(any(i.rule_id == "DL001" for i in issues))

    def test_latest_tag(self):
        issues = DL001().check(parse("FROM python:latest\n"))
        self.assertTrue(any(i.rule_id == "DL001" for i in issues))

    def test_pinned_tag(self):
        issues = DL001().check(parse("FROM python:3.11-slim\n"))
        self.assertEqual(len(issues), 0)

    def test_scratch(self):
        issues = DL001().check(parse("FROM scratch\n"))
        self.assertEqual(len(issues), 0)


class TestDL002(unittest.TestCase):
    def test_no_user(self):
        issues = DL002().check(parse("FROM python:3.11\nCMD ['app']\n"))
        self.assertTrue(any(i.rule_id == "DL002" for i in issues))

    def test_root_user(self):
        issues = DL002().check(parse("FROM python:3.11\nUSER root\nCMD ['app']\n"))
        self.assertTrue(any(i.rule_id == "DL002" for i in issues))

    def test_nonroot_user(self):
        issues = DL002().check(parse("FROM python:3.11\nUSER 1000\nCMD ['app']\n"))
        self.assertEqual(len(issues), 0)


class TestDL003(unittest.TestCase):
    def test_sudo(self):
        issues = DL003().check(parse("FROM ubuntu:22.04\nRUN sudo apt-get update\n"))
        self.assertTrue(any(i.rule_id == "DL003" for i in issues))

    def test_no_sudo(self):
        issues = DL003().check(parse("FROM ubuntu:22.04\nRUN apt-get update\n"))
        self.assertEqual(len(issues), 0)


class TestDL004(unittest.TestCase):
    def test_add_local(self):
        issues = DL004().check(parse("FROM ubuntu:22.04\nADD file.txt /app/\n"))
        self.assertTrue(any(i.rule_id == "DL004" for i in issues))

    def test_add_url(self):
        issues = DL004().check(parse("FROM ubuntu:22.04\nADD https://example.com/file /app/\n"))
        self.assertEqual(len(issues), 0)

    def test_add_tar(self):
        issues = DL004().check(parse("FROM ubuntu:22.04\nADD archive.tar.gz /app/\n"))
        self.assertEqual(len(issues), 0)

    def test_copy(self):
        issues = DL004().check(parse("FROM ubuntu:22.04\nCOPY file.txt /app/\n"))
        self.assertEqual(len(issues), 0)


class TestDL005(unittest.TestCase):
    def test_curl_pipe(self):
        issues = DL005().check(parse("FROM ubuntu:22.04\nRUN curl https://x.com/i.sh | bash\n"))
        self.assertTrue(any(i.rule_id == "DL005" for i in issues))

    def test_wget_pipe(self):
        issues = DL005().check(parse("FROM ubuntu:22.04\nRUN wget -qO- https://x.com/i.sh | sh\n"))
        self.assertTrue(any(i.rule_id == "DL005" for i in issues))

    def test_safe_curl(self):
        issues = DL005().check(parse("FROM ubuntu:22.04\nRUN curl -o /tmp/file https://x.com/f\n"))
        self.assertEqual(len(issues), 0)


class TestDL006(unittest.TestCase):
    def test_password_env(self):
        issues = DL006().check(parse("FROM ubuntu:22.04\nENV DATABASE_PASSWORD=secret\n"))
        self.assertTrue(any(i.rule_id == "DL006" for i in issues))

    def test_api_key_env(self):
        issues = DL006().check(parse("FROM ubuntu:22.04\nENV API_KEY=abc123\n"))
        self.assertTrue(any(i.rule_id == "DL006" for i in issues))

    def test_safe_env(self):
        issues = DL006().check(parse("FROM ubuntu:22.04\nENV APP_PORT=8080\n"))
        self.assertEqual(len(issues), 0)


class TestDL007(unittest.TestCase):
    def test_expose_22(self):
        issues = DL007().check(parse("FROM ubuntu:22.04\nEXPOSE 22\n"))
        self.assertTrue(any(i.rule_id == "DL007" for i in issues))

    def test_expose_other(self):
        issues = DL007().check(parse("FROM ubuntu:22.04\nEXPOSE 8080\n"))
        self.assertEqual(len(issues), 0)


class TestDL008(unittest.TestCase):
    def test_apt_upgrade(self):
        issues = DL008().check(parse("FROM ubuntu:22.04\nRUN apt-get upgrade\n"))
        self.assertTrue(any(i.rule_id == "DL008" for i in issues))

    def test_no_upgrade(self):
        issues = DL008().check(parse("FROM ubuntu:22.04\nRUN apt-get update\n"))
        self.assertEqual(len(issues), 0)


class TestDL009(unittest.TestCase):
    def test_no_recommends(self):
        issues = DL009().check(parse("FROM ubuntu:22.04\nRUN apt-get install -y curl\n"))
        self.assertTrue(any(i.rule_id == "DL009" for i in issues))

    def test_with_recommends(self):
        issues = DL009().check(parse("FROM ubuntu:22.04\nRUN apt-get install -y --no-install-recommends curl\n"))
        self.assertEqual(len(issues), 0)


class TestDL010(unittest.TestCase):
    def test_no_healthcheck(self):
        issues = DL010().check(parse("FROM ubuntu:22.04\nCMD ['app']\n"))
        self.assertTrue(any(i.rule_id == "DL010" for i in issues))

    def test_has_healthcheck(self):
        issues = DL010().check(parse("FROM ubuntu:22.04\nHEALTHCHECK CMD curl localhost\nCMD ['app']\n"))
        self.assertEqual(len(issues), 0)


class TestDL011(unittest.TestCase):
    def test_shell_form_no_entrypoint(self):
        issues = DL011().check(parse("FROM ubuntu:22.04\nCMD python app.py\n"))
        self.assertTrue(any(i.rule_id == "DL011" for i in issues))

    def test_exec_form(self):
        issues = DL011().check(parse("FROM ubuntu:22.04\nCMD [\"python\", \"app.py\"]\n"))
        self.assertEqual(len(issues), 0)

    def test_has_entrypoint(self):
        issues = DL011().check(parse("FROM ubuntu:22.04\nENTRYPOINT [\"tini\", \"--\"]\nCMD python app.py\n"))
        self.assertEqual(len(issues), 0)


class TestDL012(unittest.TestCase):
    def test_unpinned(self):
        issues = DL012().check(parse("FROM ubuntu:22.04\nRUN apt-get install -y curl\n"))
        self.assertTrue(any(i.rule_id == "DL012" for i in issues))

    def test_pinned(self):
        issues = DL012().check(parse("FROM ubuntu:22.04\nRUN apt-get install -y curl=7.68*\n"))
        self.assertEqual(len(issues), 0)


class TestDL013(unittest.TestCase):
    def test_no_cleanup(self):
        issues = DL013().check(parse("FROM ubuntu:22.04\nRUN apt-get install -y curl\n"))
        self.assertTrue(any(i.rule_id == "DL013" for i in issues))

    def test_with_cleanup(self):
        issues = DL013().check(parse(
            "FROM ubuntu:22.04\nRUN apt-get install -y curl && rm -rf /var/lib/apt/lists/*\n"
        ))
        self.assertEqual(len(issues), 0)


class TestDL014(unittest.TestCase):
    def test_shell_form_cmd(self):
        issues = DL014().check(parse("FROM ubuntu:22.04\nCMD python app.py\n"))
        self.assertTrue(any(i.rule_id == "DL014" for i in issues))

    def test_exec_form_cmd(self):
        issues = DL014().check(parse("FROM ubuntu:22.04\nCMD [\"python\", \"app.py\"]\n"))
        self.assertEqual(len(issues), 0)


class TestDL015(unittest.TestCase):
    def test_multiple_cmd(self):
        issues = DL015().check(parse("FROM ubuntu:22.04\nCMD [\"a\"]\nCMD [\"b\"]\n"))
        self.assertTrue(any(i.rule_id == "DL015" for i in issues))

    def test_single_cmd(self):
        issues = DL015().check(parse("FROM ubuntu:22.04\nCMD [\"a\"]\n"))
        self.assertEqual(len(issues), 0)


class TestDL016(unittest.TestCase):
    def test_multiple_entrypoint(self):
        issues = DL016().check(parse("FROM ubuntu:22.04\nENTRYPOINT [\"a\"]\nENTRYPOINT [\"b\"]\n"))
        self.assertTrue(any(i.rule_id == "DL016" for i in issues))

    def test_single_entrypoint(self):
        issues = DL016().check(parse("FROM ubuntu:22.04\nENTRYPOINT [\"a\"]\n"))
        self.assertEqual(len(issues), 0)


class TestDL017(unittest.TestCase):
    def test_relative_workdir(self):
        issues = DL017().check(parse("FROM ubuntu:22.04\nWORKDIR relative/path\n"))
        self.assertTrue(any(i.rule_id == "DL017" for i in issues))

    def test_absolute_workdir(self):
        issues = DL017().check(parse("FROM ubuntu:22.04\nWORKDIR /app\n"))
        self.assertEqual(len(issues), 0)


class TestDL018(unittest.TestCase):
    def test_copy_before_workdir(self):
        issues = DL018().check(parse("FROM ubuntu:22.04\nCOPY . .\nWORKDIR /app\n"))
        self.assertTrue(any(i.rule_id == "DL018" for i in issues))

    def test_workdir_before_copy(self):
        issues = DL018().check(parse("FROM ubuntu:22.04\nWORKDIR /app\nCOPY . .\n"))
        self.assertEqual(len(issues), 0)


class TestDL019(unittest.TestCase):
    def test_single_stage_non_minimal(self):
        issues = DL019().check(parse("FROM ubuntu:22.04\nCMD [\"app\"]\n"))
        self.assertTrue(any(i.rule_id == "DL019" for i in issues))

    def test_multi_stage(self):
        issues = DL019().check(parse("FROM golang:1.22 AS builder\nFROM scratch\n"))
        self.assertEqual(len(issues), 0)

    def test_scratch(self):
        issues = DL019().check(parse("FROM scratch\n"))
        self.assertEqual(len(issues), 0)


class TestDL020(unittest.TestCase):
    def test_run_chown(self):
        issues = DL020().check(parse("FROM ubuntu:22.04\nRUN chown -R app:app /data\n"))
        self.assertTrue(any(i.rule_id == "DL020" for i in issues))

    def test_no_chown(self):
        issues = DL020().check(parse("FROM ubuntu:22.04\nCOPY --chown=1000:1000 . /app\n"))
        self.assertEqual(len(issues), 0)


class TestLinter(unittest.TestCase):

    def test_good_minimal(self):
        content = _read("good_minimal.Dockerfile")
        issues = lint(content)
        errors = [i for i in issues if i.severity == Severity.ERROR]
        self.assertEqual(len(errors), 0)

    def test_bad_everything(self):
        content = _read("bad_everything.Dockerfile")
        issues = lint(content)
        rule_ids = {i.rule_id for i in issues}
        # должен сработать на многих правилах
        self.assertIn("DL001", rule_ids)
        self.assertIn("DL002", rule_ids)
        self.assertIn("DL003", rule_ids)
        self.assertIn("DL004", rule_ids)
        self.assertIn("DL005", rule_ids)
        self.assertIn("DL006", rule_ids)
        self.assertIn("DL007", rule_ids)
        self.assertIn("DL008", rule_ids)
        self.assertIn("DL014", rule_ids)
        self.assertIn("DL015", rule_ids)
        self.assertIn("DL016", rule_ids)
        self.assertIn("DL017", rule_ids)

    def test_empty(self):
        content = _read("empty.Dockerfile")
        issues = lint(content)
        self.assertEqual(len(issues), 0)

    def test_inline_disable(self):
        content = "FROM ubuntu  # docklint:disable=DL001\nUSER 1000\nHEALTHCHECK CMD curl localhost\nCMD [\"app\"]\n"
        issues = lint(content)
        self.assertFalse(any(i.rule_id == "DL001" for i in issues))

    def test_global_disable(self):
        content = "FROM ubuntu\nCMD [\"app\"]\n"
        issues = lint(content, disable=["DL001", "DL002", "DL010", "DL019"])
        rule_ids = {i.rule_id for i in issues}
        self.assertNotIn("DL001", rule_ids)
        self.assertNotIn("DL002", rule_ids)


class TestFixer(unittest.TestCase):

    def test_fix_add_to_copy(self):
        content = "FROM ubuntu:22.04\nADD file.txt /app/\n"
        issues = lint(content)
        fixed, applied = apply_fixes(content, issues)
        self.assertIn("COPY file.txt", fixed)
        self.assertNotIn("ADD file.txt", fixed)
        self.assertTrue(any(f.rule_id == "DL004" for f in applied))

    def test_fix_no_install_recommends(self):
        content = "FROM ubuntu:22.04\nRUN apt-get install -y curl\n"
        issues = lint(content)
        fixed, applied = apply_fixes(content, issues)
        self.assertIn("--no-install-recommends", fixed)

    def test_fix_apt_cache_cleanup(self):
        content = "FROM ubuntu:22.04\nRUN apt-get install -y --no-install-recommends curl\n"
        issues = lint(content)
        fixed, applied = apply_fixes(content, issues)
        self.assertIn("rm -rf /var/lib/apt/lists/*", fixed)

    def test_fix_shell_to_exec_cmd(self):
        content = "FROM ubuntu:22.04\nCMD python app.py\n"
        issues = lint(content)
        fixed, applied = apply_fixes(content, issues)
        self.assertIn('["python", "app.py"]', fixed)

    def test_fix_apt_upgrade_removal(self):
        content = "FROM ubuntu:22.04\nRUN apt-get update && apt-get upgrade\n"
        issues = lint(content)
        fixed, applied = apply_fixes(content, issues)
        self.assertNotIn("apt-get upgrade", fixed)


class TestCLIExitCodes(unittest.TestCase):

    def test_exit_0_good_file(self):
        from docklint.cli import main
        path = os.path.join(DOCKERFILES_DIR, "good_minimal.Dockerfile")
        with self.assertRaises(SystemExit) as ctx:
            main([path, "--disable", "DL012,DL019"])
        self.assertEqual(ctx.exception.code, 0)

    def test_exit_1_errors(self):
        from docklint.cli import main
        path = os.path.join(DOCKERFILES_DIR, "bad_root.Dockerfile")
        with self.assertRaises(SystemExit) as ctx:
            main([path])
        self.assertEqual(ctx.exception.code, 1)

    def test_json_output(self):
        from docklint.cli import main
        from io import StringIO
        path = os.path.join(DOCKERFILES_DIR, "bad_latest.Dockerfile")
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            with self.assertRaises(SystemExit):
                main([path, "--format", "json"])
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout
        data = json.loads(output)
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)
        self.assertIn("issues", data[0])


if __name__ == "__main__":
    unittest.main()
