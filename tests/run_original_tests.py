"""Runs the test suite of the original's source release against this package.

    python tests/run_original_tests.py FOLDER_OF_THE_SOURCE_RELEASE

The tests import `phonenumbers`; here that name leads to phonenumbers_blood. The original must not be importable."""
import importlib
import importlib.abc
import importlib.util
import os
import sys
import unittest

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
release = os.path.abspath(sys.argv[1])
sys.path.insert(0, root)


class Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name == "phonenumbers" or name.startswith("phonenumbers."):
            return importlib.util.spec_from_loader(name, self)

    def create_module(self, spec):
        return importlib.import_module("phonenumbers_blood" + spec.name[len("phonenumbers"):])

    def exec_module(self, module):
        sys.modules["phonenumbers" + module.__name__[len("phonenumbers_blood"):]] = module


sys.meta_path.insert(0, Alias())
# Only the tests folder of the release is used: its own phonenumbers folder stays out of reach.
spec = importlib.util.spec_from_file_location("tests", os.path.join(release, "tests", "__init__.py"),
                                              submodule_search_locations=[os.path.join(release, "tests")])
tests = importlib.util.module_from_spec(spec)
sys.modules["tests"] = tests
spec.loader.exec_module(tests)
import phonenumbers
assert phonenumbers.__name__ == "phonenumbers_blood"
spec = importlib.util.spec_from_file_location("testwrapper", os.path.join(release, "testwrapper.py"))
wrapper = importlib.util.module_from_spec(spec)
sys.modules["testwrapper"] = wrapper
spec.loader.exec_module(wrapper)
result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromModule(wrapper))
assert not any(name.startswith("phonenumbers.") and not m.__name__.startswith("phonenumbers_blood") for name, m in list(sys.modules.items()) if m)
sys.exit(not result.wasSuccessful())
