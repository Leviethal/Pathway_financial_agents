import importlib
mods = ["pathway", "numpy", "pandas", "lightgbm", "river", "sklearn", "rapidfuzz", "yaml", "joblib", "pytest"]
for m in mods:
    try:
        mod = importlib.import_module(m)
        print(m, getattr(mod, "__version__", "ok"))
    except Exception as e:
        print(m, "MISSING", repr(e))
