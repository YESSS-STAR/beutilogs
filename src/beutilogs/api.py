"""Public reporting and JSONL APIs."""

import json
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .analysis import analyse, current_exception, message
from .formatter import _encodable, _tty, render
from .redaction import DEFAULT_LOCALS

_write_lock = threading.RLock()
_reporting = threading.local()


def _reset_write_lock():
    global _write_lock
    _write_lock = threading.RLock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_reset_write_lock)


def _warning(error, operation):
    try:
        print(f"beutilogs: {operation} failed ({type(error).__name__})", file=sys.__stderr__)
    except Exception:
        pass


def _data(exc, include_locals, local_options, application_dirs, application_modules, explanations):
    return analyse(exc, include_locals=include_locals, local_options=local_options,
                   application_dirs=application_dirs, application_modules=application_modules,
                   explanations=explanations)


def capture(exc=None, *, include_locals=True, color=None, unicode=True,
            local_options=DEFAULT_LOCALS, application_dirs=(), application_modules=(),
            explanations=True):
    """Return a report for the supplied or currently handled exception."""
    exc = current_exception(exc)
    if exc is None:
        return "beutilogs: no active exception to report"
    if getattr(_reporting, "active", False):
        return f"beutilogs: {type(exc).__name__} (recursive report)"
    _reporting.active = True
    try:
        data = _data(exc, include_locals, local_options, application_dirs,
                     application_modules, explanations)
        return render(data, color=color, unicode=unicode)
    except Exception as error:
        _warning(error, "rendering")
        return f"beutilogs: {type(exc).__name__} (report unavailable)"
    finally:
        _reporting.active = False


def _print(text, stream):
    encoding = getattr(stream, "encoding", None)
    if encoding:
        text = text.encode(encoding, errors="backslashreplace").decode(encoding)
    print(text, file=stream)


def _report(exc=None, *, stream=None, include_locals=True, color=None, unicode=None, **options):
    stream = sys.stderr if stream is None else stream
    text = "beutilogs: report unavailable"
    try:
        text = capture(exc, include_locals=include_locals,
                       color=_tty(stream) if color is None else color,
                       unicode=_encodable(stream) if unicode is None else unicode, **options)
        _print(text, stream)
    except Exception as error:
        _warning(error, "terminal output")
        return text, False
    return text, True


def report(exc=None, *, stream=None, include_locals=True, color=None, unicode=None, **options):
    """Print an exception report and return its text."""
    return _report(exc, stream=stream, include_locals=include_locals, color=color,
                   unicode=unicode, **options)[0]


def _write(path, record, max_bytes, backups):
    payload = (json.dumps(record, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    path = Path(path)
    with _write_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        if max_bytes and path.exists():
            size = path.stat().st_size
            if size and size + len(payload) > max_bytes:
                for index in range(backups, 1, -1):
                    previous = path.with_name(f"{path.name}.{index - 1}")
                    if previous.exists():
                        previous.replace(path.with_name(f"{path.name}.{index}"))
                if backups:
                    path.replace(path.with_name(f"{path.name}.1"))
                else:
                    path.unlink()
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0)
        descriptor = os.open(path, flags, 0o600)
        try:
            remaining = memoryview(payload)
            while remaining:
                written = os.write(descriptor, remaining)
                if written == 0:
                    raise OSError("empty append")
                remaining = remaining[written:]
        finally:
            os.close(descriptor)


def log(exc=None, path="beutilogs.jsonl", *, include_locals=None, stream=None,
        local_options=DEFAULT_LOCALS, application_dirs=(), application_modules=(),
        explanations=True, tags=None, severity="error", max_bytes=0, backups=1, console=True):
    """Append a v2 JSONL record and optionally print it. Disk locals are opt-in."""
    exc = current_exception(exc)
    if exc is None:
        raise RuntimeError("beutilogs.log() called with no active exception")
    if getattr(_reporting, "active", False):
        return {"type": type(exc).__name__, "write_error": "recursive report"}
    _reporting.active = True
    try:
        try:
            data = _data(exc, include_locals is True, local_options, application_dirs,
                         application_modules, explanations)
        except Exception as error:
            _warning(error, "exception analysis")
            data = dict(type=type(exc).__name__, message=message(exc), where=None,
                        recovered_line=None, locals={}, frames=[], exception_chain=[], explanation=None)
        record = dict(data, schema_version=2, event_id=str(uuid4()),
                      time=datetime.now(timezone.utc).isoformat(),
                      severity=severity, tags={} if tags is None else tags)
        try:
            if max_bytes < 0 or not 0 <= backups <= 100:
                raise ValueError("invalid rotation limits")
            _write(path, record, max_bytes, backups)
        except Exception as error:
            _warning(error, "JSONL append")
            record["write_error"] = type(error).__name__
        if console:
            stream = sys.stderr if stream is None else stream
            try:
                _print(render(data, color=_tty(stream), unicode=_encodable(stream)), stream)
            except Exception as error:
                _warning(error, "terminal output")
        return record
    finally:
        _reporting.active = False


def read_records(path):
    """Yield legacy and v2 objects, skipping invalid and incomplete JSONL lines."""
    with open(path, "rb") as source:
        for line in source:
            if not line.endswith(b"\n"):
                break
            try:
                record = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(record, dict) and isinstance(record.get("type"), str):
                yield record
