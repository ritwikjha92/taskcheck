from pathlib import Path

from taskcheck import check_task
from taskcheck.cli import main

EX = Path(__file__).resolve().parent.parent / "examples"


def names(findings, severity=None):
    return {f.check for f in findings if severity in (None, f.severity)}


def test_good_task_is_clean():
    assert check_task(EX / "good_task") == []


def test_leaky_task_flags_the_known_problems():
    f = check_task(EX / "leaky_task")
    assert {"solution-leakage", "weak-test"} <= names(f, "error")
    assert {"flaky-verifier", "instruction-hint", "under-specified"} <= names(f, "warn")


def test_missing_pieces_are_layout_errors(tmp_path):
    (tmp_path / "instruction.md").write_text("x " * 50)
    f = check_task(tmp_path)
    msgs = " ".join(x.message for x in f if x.check == "layout")
    assert "golden solution" in msgs and "verifier" in msgs


def test_seeded_random_is_not_flagged(tmp_path):
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_a.py").write_text(
        "import random\nrandom.seed(1)\n\ndef test_a():\n    assert random.randint(0, 1) in (0, 1)\n")
    assert "flaky-verifier" not in names(check_task(tmp_path, ["flaky-verifier"]))


def test_tests_depending_on_unmentioned_path_is_error(tmp_path):
    (tmp_path / "instruction.md").write_text("Make the thing work. " * 12)
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_a.py").write_text("def test_a():\n    assert open('/app/secret_out.txt')\n")
    f = check_task(tmp_path, ["spec-coverage"])
    assert [x.severity for x in f] == ["error"]


def test_cli_exit_codes(capsys):
    assert main([str(EX / "good_task")]) == 0
    assert main([str(EX / "leaky_task")]) == 1
    capsys.readouterr()
    assert main([str(EX / "good_task"), "--json"]) == 0
    assert str(EX / "good_task") in capsys.readouterr().out


def _harbor_task(root, instruction, test_body):
    (root / "environment").mkdir(parents=True)
    (root / "environment" / "Dockerfile").write_text("FROM python:3.12-slim\n")
    (root / "solution").mkdir()
    (root / "solution" / "solve.sh").write_text("#!/usr/bin/env bash\necho done > /app/out.txt\n")
    (root / "tests").mkdir()
    (root / "tests" / "test_outputs.py").write_text(test_body)
    (root / "instruction.md").write_text(instruction)
    return root


HARBOR_TESTS = '''
def test_a():
    assert open("/app/out.txt").read() == "done"

def test_b():
    assert "client,max_requests" in "client,max_requests,x"

def test_c():
    assert "secret-expected-value-123" != ""
'''


def test_harbor_layout_is_recognised(tmp_path):
    task = _harbor_task(tmp_path / "t", "Write the word done to `/app/out.txt` and print the header "
                        "`client,max_requests`. " * 4, HARBOR_TESTS)
    f = check_task(task)
    assert "layout" not in names(f)


def test_declared_interface_is_not_a_leak_but_hidden_values_are(tmp_path):
    inst = ("Print the CSV header `client,max_requests` and write to `/app/out.txt`. "
            "Nothing else is specified here, but the answer is secret-expected-value-123. ") * 2
    f = check_task(_harbor_task(tmp_path / "t", inst, HARBOR_TESTS), only=["verifier-leakage"])
    msgs = [x.message for x in f]
    assert len(msgs) == 1 and "secret-expected-value-123" in msgs[0]



def test_assertion_context_is_counted_once(tmp_path):
    from taskcheck.checks import _count_asserts
    import ast

    fn = ast.parse("def test_x():\n    with pytest.raises(ValueError):\n        raise ValueError()\n").body[0]
    assert _count_asserts(fn) == 1
