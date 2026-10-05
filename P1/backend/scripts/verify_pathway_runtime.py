"""Print runtime identity for the Pathway interpreter used by the backend."""

import importlib.metadata
import sys

import pathway as pw

print(f"sys.executable={sys.executable}")
print(f"pathway.__file__={pw.__file__}")
try:
    print(f"pathway.__version__={pw.__version__}")
except AttributeError:
    print(f"pathway distribution version={importlib.metadata.version('pathway')}")
print(f"has pathway.Schema={hasattr(pw, 'Schema')}")
print(f"pathway.Schema={pw.Schema!r}")
