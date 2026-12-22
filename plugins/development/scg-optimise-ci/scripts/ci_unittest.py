#!/usr/bin/env python3
"""Run test files of Python's own unittest, and write the JUnit report that it cannot write itself.

  ci_unittest.py report.xml test_a.py test_b.py

A file that stops while Python reads it counts as one failed test, and so does a file that Python does not
load because another module has its name. Needs Python 3.9 or later.
"""
import os
import re
import sys
import time
import unittest
from xml.etree import ElementTree


class Counted(unittest.TextTestResult):
    passed = 0

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed += 1

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.passed += 1


def main(report, *files):
    root, good, top, others = ElementTree.Element("testsuite"), True, "", sys.path[1:]
    for file in files:
        begin, before, (top, name) = time.monotonic(), top, os.path.split(os.path.abspath(os.path.splitext(file)[0]))
        while os.path.exists(os.path.join(top, "__init__.py")):  # name the module as Python's own test finder does
            top, package = os.path.split(top)
            name = f"{package}.{name}"
        if top != before:  # another folder can hold other modules with the same names
            sys.path[:] = [top, os.getcwd(), *others]
            for key, module in list(sys.modules.items()):
                path = getattr(module, "__file__", None) or ""  # keep this script and installed packages
                if before and path.startswith(before + os.sep) and key != "__main__" and "site-packages" not in path:
                    del sys.modules[key]
        try:
            tests = unittest.defaultTestLoader.loadTestsFromName(name)
            loaded = getattr(sys.modules.get(name), "__file__", None) or file
            if os.path.realpath(loaded) != os.path.realpath(file):
                raise ImportError(f"Python loads {loaded} instead of {file}")
        except BaseException as error:  # the file stops while Python reads it: blame or skip that file alone
            def load(error=error):
                raise error
            tests = unittest.FunctionTestCase(load)
        result = unittest.TextTestRunner(resultclass=Counted).run(tests)
        spent, good = time.monotonic() - begin, good and result.wasSuccessful()
        rows = [("", "", "")] * result.passed + [("skipped", test.id(), why) for test, why in result.skipped]
        rows += [("failure", test.id(), re.search(r"^\S.*|\Z", text.rpartition("call last):")[2], re.M)[0])
                 for test, text in result.failures + result.errors]
        rows += [("failure", test.id(), "passed, but it should fail") for test in result.unexpectedSuccesses]
        for kind, *words in rows:
            title, why = ("".join(sign if sign.isprintable() else " " for sign in word) for word in words)
            test = ElementTree.SubElement(root, "testcase", file=file, name=title, time=str(spent / len(rows)))
            if kind:
                ElementTree.SubElement(test, kind, message=why)
    ElementTree.ElementTree(root).write(report)
    sys.exit(not good)


if __name__ == "__main__":
    main(*sys.argv[1:])
