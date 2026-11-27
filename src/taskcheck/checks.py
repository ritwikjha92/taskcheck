"""Checks for a benchmark task directory.

Expected layout (Terminal-Bench style, all names configurable by convention):

    task/
      instruction.md        what the agent is told
      solution.sh           golden / oracle solution (or solution.py)
      Dockerfile            environment (optional but recommended)
      tests/test_*.py       hidden verifier (pytest)

The newer Harbor / Terminal-Bench 2 layout is also understood:

    task/
      instruction.md
      task.toml
      environment/Dockerfile
      solution/solve.sh
      tests/test.sh + tests/test_*.py

Every check returns a list of Findings. Severity is "error" (task should not ship),
"warn" (reviewer should look) or "info".
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Iterable


@dataclass(frozen=True)
class Finding:
    check: str
    severity: str
    message: str
    path: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _solution_file(task: Path) -> Path | None:
    for name in ("solution.sh", "solution.py", "solve.sh", "solution/solve.sh"):
        p = task / name
        if p.is_file():
            return p
    return None


def _dockerfile(task: Path) -> Path | None:
    for name in ("Dockerfile", "environment/Dockerfile"):
        p = task / name
        if p.is_file():
            return p
    return None


_BACKTICK = re.compile(r"`([^`\n]+)`")


def _declared_interface(inst: str) -> set[str]:
    """Strings the instruction deliberately states as code (`...`): file names, flags, headers."""
    found: set[str] = set()
    for m in _BACKTICK.finditer(inst):
        token = m.group(1).strip()
        found.add(token)
        found.update(token.split())
    return found


def _test_files(task: Path) -> list[Path]:
    tests = task / "tests"
    if not tests.is_dir():
        return []
    return sorted(tests.rglob("test_*.py"))


def check_layout(task: Path) -> list[Finding]:
    out: list[Finding] = []
    if not (task / "instruction.md").is_file():
        out.append(Finding("layout", "error", "missing instruction.md", str(task)))
    if _solution_file(task) is None:
        out.append(Finding("layout", "error", "missing golden solution (solution.sh / solution.py)", str(task)))
    if not _test_files(task):
        out.append(Finding("layout", "error", "no tests/test_*.py verifier found", str(task / "tests")))
    if _dockerfile(task) is None:
        out.append(Finding("layout", "warn", "no Dockerfile: environment is not reproducible", str(task)))
    return out


_CODE_LINE = re.compile(r"[;{}]|^\s*(def|class|import|from|for|while|if|elif|else|return)\b|=\s*\S")


def _meaningful_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if len(s) < 25:
            continue
        if s.startswith(("#!", "set -", "#")):
            continue
        lines.append(re.sub(r"\s+", " ", s))
    return lines


def check_solution_leakage(task: Path) -> list[Finding]:
    """The instruction must not paste the golden solution."""
    inst = _read(task / "instruction.md")
    sol_path = _solution_file(task)
    if not inst or sol_path is None:
        return []
    inst_norm = re.sub(r"\s+", " ", inst)
    leaked = [ln for ln in _meaningful_lines(_read(sol_path)) if ln in inst_norm]
    if leaked:
        return [
            Finding(
                "solution-leakage",
                "error",
                f"{len(leaked)} solution line(s) appear verbatim in instruction.md, e.g. {leaked[0][:70]!r}",
                str(task / "instruction.md"),
            )
        ]
    return []


def check_verifier_leakage(task: Path) -> list[Finding]:
    """Hidden-test constants should not be spelled out in the instruction."""
    inst = _read(task / "instruction.md")
    declared = _declared_interface(inst)
    out: list[Finding] = []
    for tf in _test_files(task):
        seen: set[str] = set()
        try:
            tree = ast.parse(_read(tf))
        except SyntaxError:
            out.append(Finding("verifier-syntax", "error", "test file does not parse", str(tf)))
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                v = node.value.strip()
                # interface paths (/app/x) and names the prompt states as code are the
                # contract, not leaks
                if v in seen or v.startswith("/") or any(v in d for d in declared):
                    continue
                if len(v) >= 12 and " " not in v and v in inst:
                    seen.add(v)
                    out.append(
                        Finding("verifier-leakage", "warn",
                                f"hidden-test literal {v[:40]!r} is also in instruction.md", str(tf))
                    )
    return out


_NONDET = [
    (re.compile(r"\btime\.sleep\("), "uses time.sleep (timing-dependent)"),
    (re.compile(r"\brandom\.(random|randint|choice|shuffle)\("), "uses random without a visible seed"),
    (re.compile(r"\b(datetime\.now|datetime\.utcnow|time\.time)\("), "reads the wall clock"),
    (re.compile(r"\b(requests\.(get|post)|urllib\.request|socket\.)"), "touches the network"),
    (re.compile(r"\buuid\.uuid4\("), "uses uuid4 (non-deterministic)"),
]


def check_flaky_verifier(task: Path) -> list[Finding]:
    out: list[Finding] = []
    for tf in _test_files(task):
        text = _read(tf)
        for pat, why in _NONDET:
            if pat.search(text):
                if "random" in why and re.search(r"random\.seed\(|Random\(\s*\d", text):
                    continue
                out.append(Finding("flaky-verifier", "warn", why, str(tf)))
    return out


def _count_asserts(fn: ast.FunctionDef) -> int:
    n = 0
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            n += 1
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in {"raises", "approx", "fail"} or name.startswith("assert"):
                n += 1
        elif isinstance(node, ast.With):
            for item in node.items:
                c = item.context_expr
                if isinstance(c, ast.Call):
                    f = c.func
                    nm = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                    if nm in {"raises", "warns"}:
                        n += 1
    return n


def check_weak_tests(task: Path) -> list[Finding]:
    out: list[Finding] = []
    total_tests = 0
    for tf in _test_files(task):
        try:
            tree = ast.parse(_read(tf))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                total_tests += 1
                if _count_asserts(node) == 0:
                    out.append(Finding("weak-test", "error",
                                       f"{node.name} has no assertion", str(tf)))
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Assert):
                        t = sub.test
                        if isinstance(t, ast.Constant) and bool(t.value):
                            out.append(Finding("weak-test", "error",
                                               f"{node.name} asserts a constant truth", str(tf)))
    if 0 < total_tests < 3:
        out.append(Finding("weak-test", "warn",
                           f"only {total_tests} test(s); a shortcut may satisfy them", str(task / "tests")))
    return out


_HINT = re.compile(
    r"\b(you should (just )?(use|run|call|change|replace)|the (fix|answer|bug) is|simply (change|replace|set)|"
    r"on line \d+|in function `?\w+`? at)\b", re.I)


def check_instruction_hints(task: Path) -> list[Finding]:
    inst = _read(task / "instruction.md")
    out: list[Finding] = []
    for m in _HINT.finditer(inst):
        out.append(Finding("instruction-hint", "warn",
                           f"instruction may hand over the fix: {m.group(0)!r}", str(task / "instruction.md")))
    if inst and len(inst.split()) < 40:
        out.append(Finding("under-specified", "warn",
                           "instruction is very short; behaviour the tests check may not be stated",
                           str(task / "instruction.md")))
    return out


def check_tests_reference_spec(task: Path) -> list[Finding]:
    """Paths the tests read/write should be mentioned in the instruction (else under-specified)."""
    inst = _read(task / "instruction.md")
    out: list[Finding] = []
    path_re = re.compile(r"""['"](/[A-Za-z0-9_./-]{3,})['"]""")
    seen: set[str] = set()
    for tf in _test_files(task):
        for m in path_re.finditer(_read(tf)):
            p = m.group(1)
            if p in seen or p.startswith(("/tmp", "/proc", "/dev", "/usr", "/bin", "/etc/os")):
                continue
            seen.add(p)
            if p not in inst:
                out.append(Finding("under-specified", "error",
                                   f"tests depend on {p} but instruction.md never mentions it", str(tf)))
    return out


CHECKS: dict[str, Callable[[Path], list[Finding]]] = {
    "layout": check_layout,
    "solution-leakage": check_solution_leakage,
    "verifier-leakage": check_verifier_leakage,
    "flaky-verifier": check_flaky_verifier,
    "weak-test": check_weak_tests,
    "instruction-hint": check_instruction_hints,
    "spec-coverage": check_tests_reference_spec,
}


def check_task(task_dir: str | Path, only: Iterable[str] | None = None) -> list[Finding]:
    task = Path(task_dir)
    names = list(only) if only else list(CHECKS)
    findings: list[Finding] = []
    for name in names:
        findings.extend(CHECKS[name](task))
    return findings
