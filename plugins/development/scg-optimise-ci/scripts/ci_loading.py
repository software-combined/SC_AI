#!/usr/bin/env python3
"""Measure how much of a test command is testing. The rest is loading code, set-up and the runner itself.

  ci_loading.py npx vitest run --reporter=junit --outputFile={report}
  ci_loading.py python3 -m pytest --junitxml={report}

Runs the command once and puts the path of a new JUnit report, a file or a folder, in place of {report}. Then it
compares the time inside the tests with the processor time, or with the time on the clock if that is longer. On
Windows it knows only the clock, so give the runner one worker there. Processor time leaves out services that
outlive the command, such as a build daemon. Needs Python 3.9 or later.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from xml.etree import ElementTree


def main(command):
    if not any("{report}" in word for word in command):
        raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder, "report.xml")
        words = [word.replace("{report}", str(report)) for word in command]
        words[0] = shutil.which(words[0]) or words[0]  # on Windows npx is npx.cmd
        begin, before = time.monotonic(), os.times()
        code = subprocess.run(words).returncode
        clock, after = time.monotonic() - begin, os.times()
        try:
            tests = [test for path in list(report.rglob("*.xml")) or [report]
                     for test in ElementTree.parse(path).iter("testcase")]
        except (OSError, ElementTree.ParseError) as error:
            raise SystemExit(f"The command ended with code {code} and left no readable report: {error}")
    processor = sum(after[2:4]) - sum(before[2:4])
    inside = sum(float((test.get("time") or "0").replace(",", "")) for test in tests)
    outside = max(0, 1 - inside / max(clock, processor))
    print(f"\n{clock:,.1f} s on the clock, {processor:,.1f} s of processor time, {inside:,.1f} s inside {len(tests):,} tests.")
    print(f"{outside:.0%} of the work is not testing.", "Load less code before you split the tests or buy machines."
          if outside > 0.5 else "The tests themselves take most of it.")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
