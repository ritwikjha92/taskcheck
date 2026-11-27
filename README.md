# taskcheck

A small, dependency-free quality gate for **Terminal-Bench / SWE-bench style benchmark tasks**.
It reads a task folder and reports the problems reviewers keep finding by hand: a golden
solution pasted into the prompt, tests that cannot fail, flaky verifiers, and tests that
check behaviour the prompt never states.

Both task layouts are understood:

```
classic                          Harbor / Terminal-Bench 2
task/                            task/
  instruction.md                   instruction.md
  solution.sh                      task.toml
  Dockerfile                       environment/Dockerfile
  tests/test_*.py                  solution/solve.sh
                                   tests/test.sh + tests/test_*.py
```

## Install and run

```bash
pip install -e .
taskcheck path/to/task [more/tasks ...]
taskcheck path/to/task --json
taskcheck path/to/task --strict        # warnings also fail
```

Exit code is `1` when any task has an error (or a warning with `--strict`), so it can gate CI.

## Checks

| Check | Severity | What it catches |
| --- | --- | --- |
| `layout` | error / warn | missing instruction, golden solution, tests, Dockerfile |
| `solution-leakage` | error | solution lines that appear verbatim in `instruction.md` |
| `verifier-leakage` | warn | non-path literals from hidden tests repeated in the prompt |
| `weak-test` | error / warn | tests with no assertion, `assert True`, fewer than 3 tests |
| `flaky-verifier` | warn | `sleep`, unseeded `random`, wall clock, network, `uuid4` in tests |
| `instruction-hint` | warn | "the fix is...", "simply replace...", very short prompts |
| `spec-coverage` | error | paths the tests read but the instruction never mentions |

Interface paths (for example `/app/result.txt`) and anything the prompt states as code in backticks
(file names, flags, a required CSV header) are the task's contract, so they are not reported as leaks.

## Example

```
$ taskcheck examples/good_task examples/leaky_task
== examples/good_task: 0 error(s), 0 warning(s)
== examples/leaky_task: 3 error(s), 7 warning(s)
  [error] solution-leakage: 1 solution line(s) appear verbatim in instruction.md ...
  [error] weak-test: test_always_true asserts a constant truth
  ...
```

`examples/` holds two tiny synthetic tasks written for this repo: one clean, one deliberately broken.

## Limits

These are static checks. They do not run the oracle or a shortcut solution in Docker, and they
cannot judge difficulty. Treat a clean result as "no obvious defects", not "good task".
For the dynamic side (oracle must pass, a naive shortcut must fail) see
[agentic-bench-tasks](https://github.com/ritwikjha92/agentic-bench-tasks), which runs both in CI.

## Development

```bash
pip install -e ".[dev]"
pytest
```

MIT licensed.
