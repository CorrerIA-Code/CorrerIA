"""Os testes do que é comum aos apps em Python (shared/python), uma vez só: python3 shared/tests/run.py [arquivo …]"""
import importlib.machinery
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def as_package():
    """`from shared import banco` acha o shared/python daqui, como acha a cópia dentro de um app."""
    if "shared" not in sys.modules:
        pkg = types.ModuleType("shared")
        pkg.__path__ = [os.path.join(os.path.dirname(HERE), "python")]
        pkg.__spec__ = importlib.machinery.ModuleSpec("shared", None, is_package=True)
        sys.modules["shared"] = pkg


if __name__ == "__main__":
    as_package()
    sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "testing", "python")]
    names = [os.path.basename(a)[:-3] for a in sys.argv[1:]]
    suite = unittest.defaultTestLoader.loadTestsFromNames(names) if names else unittest.defaultTestLoader.discover(HERE)
    sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
