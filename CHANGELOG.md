# Changelog

## 0.2.0
- Understand the Harbor / Terminal-Bench 2 layout (`environment/Dockerfile`, `solution/solve.sh`).
- `verifier-leakage` no longer reports names the instruction states as code in backticks
  (file names, flags, required headers); each leaked literal is reported once per test file.
- Two new tests cover both changes.

## 0.1.0
- First release: layout, solution-leakage, verifier-leakage, weak-test, flaky-verifier,
  instruction-hint and spec-coverage checks.
