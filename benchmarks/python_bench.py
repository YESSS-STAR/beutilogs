"""Run with PYTHONPATH=src python benchmarks/python_bench.py."""
import inspect
import json
import platform
import statistics
import tempfile
import timeit
import tracemalloc
from pathlib import Path

import beutilogs


def divide():
    return 1 / 0


def middle():
    return divide()


def caught(fn, nested=False):
    try:
        if nested:
            try:
                fn()
            except ZeroDivisionError as error:
                raise RuntimeError("chained") from error
        fn()
    except Exception as error:
        return error


one = ZeroDivisionError("no traceback")
try:
    1 / 0
except ZeroDivisionError as error:
    one = error
three = caught(middle)
chain = caught(middle, nested=True)


def measure(name, callback, number=500):
    times = timeit.repeat(callback, number=number, repeat=5)
    tracemalloc.start()
    callback()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{name:20} {statistics.median(times) / number * 1e6:9.1f} us/op {peak:9} B peak")


print(platform.platform(), platform.python_version(), beutilogs.__version__)
kwargs = {"color": False, "include_locals": False}
measure("capture one", lambda: beutilogs.capture(one, **kwargs))
measure("capture three", lambda: beutilogs.capture(three, **kwargs))
measure("capture nested", lambda: beutilogs.capture(chain, **kwargs))
try:
    group = ExceptionGroup("group", [three, chain])
except NameError:
    pass
else:
    measure("capture group", lambda: beutilogs.capture(group, **kwargs))

if "console" in inspect.signature(beutilogs.log).parameters:
    from beutilogs.redaction import DEFAULT_LOCALS, inspect_locals
    from beutilogs.source_resolver import SourceResolver

    def variables():
        password = "sample"
        data = {"values": list(range(10000)), "api_key": "sample"}
        return inspect_locals(inspect.currentframe(), DEFAULT_LOCALS)

    measure("inspect large locals", variables)
    measure("source resolution", lambda: SourceResolver().locate(three.__traceback__))
    with tempfile.TemporaryDirectory() as directory:
        file = Path(directory) / "errors.jsonl"
        record = beutilogs.log(three, file, console=False)
        measure("JSON serialization", lambda: json.dumps(record))
        measure("JSONL append", lambda: beutilogs.log(three, file, console=False))
