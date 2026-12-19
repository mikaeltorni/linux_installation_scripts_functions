#!/usr/bin/env python3
"""component_menu.sh helper tests (split from test_component_framework.py):
the on/total count helpers and the menu source regression checks."""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

def test_count_helpers():
    """The menu should report enabled/total counts like the '5/8' indicator."""
    script = f"""
set -uo pipefail
source "{REPO}/component_menu.sh"
CM_COMP_IDS[r]="x1 x2 x3 x4"
CM_COMP_ON["r|x1"]=1; CM_COMP_ON["r|x2"]=0; CM_COMP_ON["r|x3"]=1; CM_COMP_ON["r|x4"]=0
printf '%s/%s\\n' "$(cm_repo_on_count r)" "$(cm_repo_total_count r)"
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "2/4"

def test_unused_monitor_label_helper_is_gone():
    """Menu render uses connector names; the unused label accessor must stay gone."""
    menu = (REPO / "component_menu.sh").read_text(encoding="utf-8")
    assert "cm_monitor_label()" not in menu
    assert "CM_MONITOR_LABELS" not in menu
    assert "CM_MONITOR_CONNECTORS" in menu


if __name__ == "__main__":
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
