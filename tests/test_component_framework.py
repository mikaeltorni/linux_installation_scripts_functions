#!/usr/bin/env python3
"""Behavioral tests for the shared installer component framework.

Entry facade for the split component-framework suites (the original monolithic
file was split per SRP into focused siblings, all kept runnable both directly
and under pytest):

  - test_component_framework_runtime.py - component_runtime.sh CLI contract
  - test_component_framework_core.py    - ISC_CORE / preflight hook semantics
  - test_component_framework_loader.py  - component_loader.sh resolution
  - test_component_framework_helpers.py - installer_helpers.sh + shared logging
  - test_component_framework_menu.py    - component_menu.sh count helpers

This facade keeps the shared-Python-logging tests (their log_call trace
assertion records this file's name) and, when run directly, imports and runs
every sibling suite. The sibling imports live inside the __main__ guard so
pytest collects each suite exactly once from its own module.

Exercises component_runtime.sh (the per-repository --list-components / --select
/ --default contract), component_menu.sh (count helpers), and
component_loader.sh (library resolution + activation) entirely through isolated
Bash subprocesses with a synthetic manifest. No installers run and no system
state changes.
"""

import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from logging_utils import get_logger, log_call


def test_python_logging_get_logger_is_idempotent():
    """get_logger should attach one best-effort handler per logger name."""
    name = f"component-framework-test-{uuid.uuid4()}"
    logger = get_logger(name, "python_logging_tests.log")
    again = get_logger(name, "python_logging_tests.log")
    assert logger is again
    assert len(logger.handlers) == 1
    logger.info("idempotent logger test")
    log_file = REPO / ".log" / "python_logging_tests.log"
    assert log_file.is_file()
    assert "idempotent logger test" in log_file.read_text()


def test_python_log_call_records_arguments_and_return_value():
    """log_call should record ENTER args and EXIT return value."""
    name = f"component-framework-trace-test-{uuid.uuid4()}"
    logger = get_logger(name, "python_trace_tests.log")

    @log_call(logger)
    def combine(prefix, count=1):
        return f"{prefix}:{count}"

    assert combine("alpha", count=3) == "alpha:3"
    text = (REPO / ".log" / "python_trace_tests.log").read_text()
    assert "ENTER test_component_framework.py:test_python_log_call_records_arguments_and_return_value.<locals>.combine(prefix='alpha', count=3)" in text
    assert "EXIT test_component_framework.py:test_python_log_call_records_arguments_and_return_value.<locals>.combine -> 'alpha:3'" in text


if __name__ == "__main__":
    # Direct execution runs the whole split suite; pytest collects the facade's
    # own tests only, because these imports happen solely under __main__.
    from test_component_framework_core import *  # noqa: F401,F403
    from test_component_framework_helpers import *  # noqa: F401,F403
    from test_component_framework_loader import *  # noqa: F401,F403
    from test_component_framework_menu import *  # noqa: F401,F403
    from test_component_framework_runtime import *  # noqa: F401,F403

    tests = [v for n, v in globals().items() if n.startswith("test_") and callable(v)]
    failures = 0
    for test in sorted(tests, key=lambda item: item.__name__):
        try:
            test()
            print(f"PASS: {test.__doc__}")
        except Exception as error:  # noqa: BLE001
            failures += 1
            print(f"FAIL: {test.__doc__} - {error}")
    raise SystemExit(failures)
