"""Test bootstrap: load each build's modules by file path.

Two builds ship an app.py, so modules are loaded under unique names
instead of relying on sys.path imports.
"""

import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(module_name, *path_parts):
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = os.path.join(ROOT, *path_parts)
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
