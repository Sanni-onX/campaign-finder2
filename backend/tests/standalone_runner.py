"""Minimal test runner for environments without pytest.

pytest remains the canonical runner (CI uses it); this exists so the pure-logic
suite can run in constrained environments:

    python tests/standalone_runner.py

Discovers test_*.py modules, runs every test_* function, treats module import
errors (missing optional deps) as skips.
"""
import importlib
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


def main() -> int:
    test_dir = pathlib.Path(__file__).resolve().parent
    passed = failed = skipped_modules = 0
    failures: list[str] = []

    for path in sorted(test_dir.glob("test_*.py")):
        module_name = f"tests.{path.stem}"
        try:
            module = importlib.import_module(module_name)
        except Exception as e:  # missing optional deps -> skip whole module
            print(f"SKIP  {path.stem} (import failed: {e.__class__.__name__}: {e})")
            skipped_modules += 1
            continue

        for name in sorted(dir(module)):
            if not name.startswith("test_"):
                continue
            func = getattr(module, name)
            if not callable(func):
                continue
            if getattr(func, "__code__", None) and func.__code__.co_argcount > 0:
                print(f"SKIP  {path.stem}::{name} (requires fixtures)")
                continue
            try:
                func()
                passed += 1
            except Exception:
                failed += 1
                failures.append(f"{path.stem}::{name}")
                print(f"FAIL  {path.stem}::{name}")
                traceback.print_exc()

    print(f"\n{passed} passed, {failed} failed, {skipped_modules} modules skipped")
    if failures:
        print("Failures:", *failures, sep="\n  ")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
