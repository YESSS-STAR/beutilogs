"""Run with PYTHONPATH=src python benchmarks/python_capture.py."""

import io
import json
import os
import platform
import statistics
import tempfile
import timeit
import tracemalloc
from pathlib import Path

import beutilogs


def one():
    numbers = [1, 2, 3]
    try:
        return numbers[99]
    except IndexError as exc:
        return exc


def fail():
    return {}["missing"]


def forward():
    return fail()


def three():
    try:
        forward()
    except KeyError as exc:
        return exc


def nested():
    try:
        fail()
    except KeyError as first:
        try:
            raise RuntimeError("worker") from first
        except RuntimeError as exc:
            return exc


def large():
    data = list(range(100_000))
    token = "sample"
    try:
        return data[len(data) + len(token)]
    except IndexError as exc:
        return exc


def measure(name, callback, count=500):
    callback()
    seconds = statistics.median(timeit.repeat(callback, repeat=7, number=count))
    tracemalloc.start()
    callback()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{name:23} {seconds * 1_000_000 / count:9.1f} us/op {peak:9} bytes peak")


def main():
    print(platform.platform(), platform.python_version(), beutilogs.__version__)
    errors = {"one frame": one(), "three frames": three(), "nested": nested(), "large local": large()}
    if hasattr(__import__("builtins"), "ExceptionGroup"):
        errors["group"] = ExceptionGroup("workers", [three(), nested()])
    for label, error in errors.items():
        measure(label, lambda: beutilogs.capture(error, color=False))
    with tempfile.TemporaryDirectory() as directory, open(os.devnull, "w") as stream:
        path = Path(directory) / "errors.jsonl"
        def append():
            return beutilogs.log(errors["three frames"], str(path), stream=stream, include_locals=False)
        result = append()
        measure("JSON serialization", lambda: json.dumps(result))
        measure("log with terminal sink", append, count=150)
        if hasattr(beutilogs, "LocalOptions"):
            from beutilogs.redaction import DEFAULT_LOCALS, inspect_locals
            from beutilogs.source_resolver import SourceResolver
            tb = errors["large local"].__traceback__
            measure("local inspection", lambda: inspect_locals(tb.tb_frame, DEFAULT_LOCALS))
            measure("source resolution", lambda: SourceResolver().locate(tb))


if __name__ == "__main__":
    main()
