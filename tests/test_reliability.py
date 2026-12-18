import asyncio
import io
import logging
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

import beutilogs


def raised():
    try:
        {}["missing"]
    except KeyError as error:
        return error


def test_disk_locals_and_nested_redaction(tmp_path):
    class Dangerous:
        def __repr__(self):
            pytest.fail("custom repr was called")

    def fail():
        password = "hidden-password"
        data = {"private_key": "hidden-key", "object": Dangerous(), "ok": 1}
        data["cycle"] = data
        account = "hidden-account"
        raise ValueError("invalid")

    with pytest.raises(ValueError) as caught:
        fail()
    path = tmp_path / "nested" / "log.jsonl"
    assert beutilogs.log(caught.value, path, console=False)["locals"] == {}
    options = beutilogs.LocalOptions(sensitive_patterns=("(?i)^account$",))
    local = beutilogs.log(caught.value, path, include_locals=True, local_options=options,
                          console=False)["locals"]
    assert local["password"] == local["account"] == "<redacted>"
    assert "hidden-key" not in local["data"]
    assert "<object>" in local["data"] and "<recursive>" in local["data"]
    assert len(list(beutilogs.read_records(path))) == 2


def test_source_changes_and_missing_file(tmp_path):
    path = tmp_path / "script.py"
    source = "def run():\n    return 1 / 0\n"
    path.write_text(source, encoding="utf-8")
    namespace = {}
    exec(compile(source, str(path), "exec"), namespace)
    with pytest.raises(ZeroDivisionError) as caught:
        namespace["run"]()
    target = tmp_path / "events.jsonl"
    path.write_text("def run():\n    # unrelated\n", encoding="utf-8")
    where = beutilogs.log(caught.value, target, console=False)["where"]
    assert (where["line"], where["source"], where["location_confidence"]) == (2, "", "uncertain")
    path.unlink()
    assert beutilogs.log(caught.value, target, console=False)["where"]["location_confidence"] == "uncertain"


def test_hook_order_and_failed_output(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "excepthook", lambda *args: calls.append(args))
    original = sys.excepthook

    class Broken(io.StringIO):
        def write(self, text):
            raise OSError("stream closed")

    first = beutilogs.install(stream=io.StringIO())
    second = beutilogs.install(stream=Broken())
    try:
        first()
        error = raised()
        sys.excepthook(type(error), error, error.__traceback__)
        assert calls == [(type(error), error, error.__traceback__)]
    finally:
        second()
        first()
    assert sys.excepthook is original


def test_encoding_and_no_color(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding="ascii")
    output = beutilogs.report(ValueError("été\x1b"), stream=stream, color=True)
    stream.flush()
    assert "\x1b" not in output
    assert buffer.getvalue().startswith(b"+-")
    assert b"\\xe9" in buffer.getvalue()


def test_groups_cycles_and_suppression(tmp_path):
    target = tmp_path / "events.jsonl"
    outer = ValueError("outer")
    inner = raised()
    outer.__cause__ = inner
    inner.__cause__ = outer
    data = beutilogs.log(outer, target, console=False)
    assert data["exception_chain"][-1]["reference"] == 0
    outer.__cause__ = None
    outer.__context__ = inner
    assert not beutilogs.log(outer, target, console=False)["exception_chain"]
    if sys.version_info >= (3, 11):
        group = BaseExceptionGroup("group", [KeyboardInterrupt(), ValueError("leaf")])
        data = beutilogs.log(group, target, console=False)
        assert [node["type"] for node in data["exception_chain"]] == ["KeyboardInterrupt", "ValueError"]


def test_concurrent_logging_rotation_and_legacy_records(tmp_path):
    path = tmp_path / "events.jsonl"
    error = raised()
    with ThreadPoolExecutor(max_workers=8) as pool:
        records = list(pool.map(lambda _: beutilogs.log(error, path, console=False), range(40)))
    assert len(list(beutilogs.read_records(path))) == 40
    assert len({item["event_id"] for item in records}) == 40
    assert len({item["fingerprint"] for item in records}) == 1
    beutilogs.log(error, path, console=False, max_bytes=1)
    assert len(list(beutilogs.read_records(path.with_suffix(".jsonl.1")))) == 40
    with path.open("ab") as stream:
        stream.write(b'bad\n{"type":"ValueError"}\n{"type":"partial"}')
    assert [entry["type"] for entry in beutilogs.read_records(path)] == ["KeyError", "ValueError"]
    assert beutilogs.log(error, tmp_path, console=False)["write_error"]


def test_logging_handler_deduplicates(tmp_path):
    logger = logging.Logger("beutilogs.test")
    path = tmp_path / "log.jsonl"
    for _ in range(2):
        logger.addHandler(beutilogs.BeutilogsHandler(path, console=False))
    logger.error("no exception")
    try:
        int("invalid")
    except ValueError:
        logger.exception("failed")
    assert [record["severity"] for record in beutilogs.read_records(path)] == ["error"]


def test_generator_protocols(capsys):
    @beutilogs.watch
    def sequence():
        yield 1
        raise ValueError("sync generator")

    @beutilogs.watch
    async def async_sequence():
        result = yield 1
        assert result == 2
        raise ValueError("async generator")

    generator = sequence()
    assert next(generator) == 1
    with pytest.raises(ValueError):
        next(generator)

    async def run():
        generator = async_sequence()
        assert await anext(generator) == 1
        with pytest.raises(ValueError):
            await generator.asend(2)

    asyncio.run(run())
    result = capsys.readouterr().err
    assert "sync generator" in result and "async generator" in result


def test_thread_exception_is_logged(tmp_path):
    import threading

    path = tmp_path / "thread.jsonl"
    previous = threading.excepthook
    undo = beutilogs.install(path=path, console=False)
    try:
        def worker():
            raise RuntimeError("thread failure")

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join()
    finally:
        undo()
    assert threading.excepthook is previous
    assert [record["message"] for record in beutilogs.read_records(path)] == ["thread failure"]


def test_large_chain_is_bounded(tmp_path):
    error = raised()
    for index in range(100):
        parent = RuntimeError(str(index))
        parent.__cause__ = error
        error = parent
    data = beutilogs.log(error, tmp_path / "chain.jsonl", console=False)
    assert len(data["exception_chain"]) == 64
    assert data["exception_chain_truncated"] is True
