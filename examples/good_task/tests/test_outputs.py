import subprocess
from pathlib import Path


def run():
    subprocess.run(["bash", "/app/count.sh"], check=True)
    return Path("/app/result.txt").read_text().splitlines()


def test_sorted_by_count_then_code():
    assert run()[0].split()[1] >= run()[-1].split()[1]


def test_ignores_non_error_levels():
    assert all(not line.startswith("000") for line in run())


def test_malformed_lines_do_not_fail():
    assert subprocess.run(["bash", "/app/count.sh"]).returncode == 0
