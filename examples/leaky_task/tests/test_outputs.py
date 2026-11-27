import random
import time


def test_runs():
    time.sleep(1)
    x = random.randint(0, 3)
    print(x)


def test_always_true():
    assert True


def test_reads_hidden():
    assert open("/app/hidden_expected.txt").read() != ""
