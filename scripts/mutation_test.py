"""Mutation testing: are the engine's tests strong enough to notice a wrong rule?

Makes one small deliberate mistake at a time in engine/core.py (for example >= becomes >, + becomes -,
or 15 becomes 16) and runs tests/test_engine.py. A good test suite fails for every mistake ("killed").
The file on disk is never changed.

    python scripts/mutation_test.py
"""

import ast
import copy
import importlib
import io
import multiprocessing
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SOURCE = ROOT / "engine" / "core.py"
TIMEOUT = 15  # a mistake can create an endless loop; that also counts as noticed

COMPARE = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
ARITHMETIC = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}


def mutants(tree):
    """(line, description, changed tree) for each possible small mistake in the rules."""
    in_text = {id(n) for f in ast.walk(tree) if isinstance(f, ast.JoinedStr) for n in ast.walk(f)}
    for index, node in enumerate(ast.walk(tree)):
        if id(node) in in_text:
            continue  # wording of messages, not a rule
        changes = []
        if isinstance(node, ast.Compare):
            for swap in COMPARE.items():
                if type(node.ops[0]) is swap[0]:
                    changes.append((f"{swap[0].__name__} -> {swap[1].__name__}", lambda n, new=swap[1]: n.ops.__setitem__(0, new())))
        elif isinstance(node, ast.BinOp) and type(node.op) in ARITHMETIC:
            new = ARITHMETIC[type(node.op)]
            changes.append((f"{type(node.op).__name__} -> {new.__name__}", lambda n, new=new: setattr(n, "op", new())))
        elif isinstance(node, ast.BoolOp):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            changes.append((f"{type(node.op).__name__} -> {new.__name__}", lambda n, new=new: setattr(n, "op", new())))
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            changes.append((f"{node.value} -> {node.value + 1}", lambda n: setattr(n, "value", n.value + 1)))
        for description, change in changes:
            changed = copy.deepcopy(tree)
            change(next(n for i, n in enumerate(ast.walk(changed)) if i == index))
            yield node.lineno, description, ast.fix_missing_locations(changed)


def tests_pass(tree):
    module = types.ModuleType("engine.core")
    module.__file__ = str(SOURCE)
    sys.modules["engine.core"] = module
    exec(compile(tree, str(SOURCE), "exec"), module.__dict__)
    importlib.import_module("engine").core = module
    sys.modules.pop("tests.test_engine", None)
    suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_engine")
    return unittest.TextTestRunner(stream=io.StringIO(), failfast=True).run(suite).wasSuccessful()


def child(tree, queue):
    try:
        queue.put(tests_pass(tree))
    except Exception:  # the mistake broke the module itself
        queue.put(False)


def survives(job):
    line, description, tree = job
    queue = multiprocessing.Queue()
    process = multiprocessing.Process(target=child, args=(tree, queue))
    process.start()
    process.join(TIMEOUT)
    if process.is_alive():
        process.kill()
        return line, description, False
    return line, description, queue.get(timeout=5) if process.exitcode == 0 else False


def main():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    if not tests_pass(tree):
        sys.exit("The engine tests must pass before mutation testing.")
    from concurrent.futures import ThreadPoolExecutor

    jobs = list(mutants(tree))
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(survives, jobs))
    alive = [r for r in results if r[2]]
    killed = len(results) - len(alive)
    print(f"{len(results)} deliberate mistakes, {killed} noticed by the tests ({killed * 100 / len(results):.0f}%).")
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    for line, description, _ in alive:
        print(f"  not noticed: line {line}: {description:<16} {lines[line - 1].strip()}")


if __name__ == "__main__":
    main()
