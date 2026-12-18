"""Minimal runnable checks: ``python tests/test_beutilogs.py`` or ``pytest``."""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import beutilogs  # noqa: E402


def _boom():
    numbers = [1, 2, 3]
    return numbers[99]  # IndexError raised here


def test_capture_names_the_real_line():
    try:
        _boom()
    except Exception as exc:
        text = beutilogs.capture(exc, color=False)
    assert "IndexError" in text
    assert "list index out of range" in text
    assert "bug here" in text
    assert "numbers[99]" in text          # the real source line, not a blank one
    assert "numbers = [1, 2, 3]" in text  # locals from the culprit frame
    assert "traceback (full chain)" in text


def test_blank_reported_line_is_uncertain():
    """A neighboring statement provides no evidence of the failing instruction."""
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "moved.py"
        code = compile("raise ValueError('before')", str(path), "exec")
        path.write_text("\nprint('unrelated')\n", encoding="utf-8")
        try:
            exec(code, {})
        except ValueError as exc:
            record = beutilogs.log(exc, Path(tmp) / "errors.jsonl", console=False)
        assert record["where"]["line"] == 1
        assert record["where"]["source"] == ""
        assert record["where"]["location_confidence"] == "uncertain"
        assert record["recovered_line"] is None


def test_log_writes_jsonl():
    record = None
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "errors.jsonl")
        try:
            _boom()
        except Exception as exc:
            record = beutilogs.log(exc, path, include_locals=True, console=False)
        with open(path, encoding="utf-8") as fh:
            line = json.loads(fh.readline())
    assert record["type"] == "IndexError"
    assert line["where"]["function"] == "_boom"
    assert "numbers[99]" in line["where"]["source"]
    assert line["locals"]["numbers"] == "[1, 2, 3]"


def test_live_frame_reports_raise_site_not_except_site():
    """Caught-and-re-logged errors must blame the raise line, not the handler."""
    try:
        raise ValueError("boom")
    except ValueError as exc:
        expected = exc.__traceback__.tb_lineno  # the `raise` line, in this frame
        text = beutilogs.capture(exc, color=False)  # frame is still live here
    assert "test_beutilogs.py" in text
    assert f"{expected} in test_live_frame_reports_raise_site_not_except_site()" in text
    assert 'raise ValueError("boom")' in text


def test_missing_source_is_labelled_not_faked():
    code = compile("raise ValueError('gone')", "<virtual>", "exec")
    try:
        exec(code, {})
    except Exception as exc:
        text = beutilogs.capture(exc, color=False)
    assert "source unavailable" in text


def test_huge_local_does_not_blow_up_the_report():
    big = list(range(100_000))
    try:
        raise RuntimeError("with a big local")
    except RuntimeError as exc:
        text = beutilogs.capture(exc, color=False)
    assert len(text) < 2000          # repr is bounded, not a 1.5 MB string
    assert "..." in text


def test_watch_reports_and_reraises():
    import io

    @beutilogs.watch
    def fail():
        raise ValueError("watched")

    stream = io.StringIO()
    original, sys.stderr = sys.stderr, stream
    try:
        try:
            fail()
        except ValueError:
            pass
    finally:
        sys.stderr = original
    assert "ValueError" in stream.getvalue()
    assert "watched" in stream.getvalue()


def test_watch_supports_async_functions():
    import asyncio
    import io

    @beutilogs.watch
    async def fail():
        raise ValueError("async watched")

    stream = io.StringIO()
    original, sys.stderr = sys.stderr, stream
    try:
        try:
            asyncio.run(fail())
        except ValueError:
            pass
    finally:
        sys.stderr = original
    assert "async watched" in stream.getvalue()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"{len(tests)} passed")
