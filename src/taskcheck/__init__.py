"""taskcheck: static quality gate for Terminal-Bench / SWE-bench style task folders."""

from .checks import Finding, check_task, CHECKS

__all__ = ["Finding", "check_task", "CHECKS"]
__version__ = "0.2.0"
