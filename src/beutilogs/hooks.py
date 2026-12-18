"""Reversible, nestable exception hooks."""

import sys
import threading

from .api import _report, log

_lock = threading.RLock()
_running = threading.local()


def _active(hook):
    while getattr(hook, "_beutilogs_inactive", False):
        hook = hook._beutilogs_previous
    return hook


def install(*, stream=None, path=None, include_locals=None, **options):
    """Install main-thread and thread hooks and return an idempotent undo callable."""
    with _lock:
        previous = sys.excepthook
        previous_thread = threading.excepthook

        def emit(exc):
            if path is not None:
                return "write_error" not in log(
                    exc, path, include_locals=include_locals, stream=stream, **options)
            _, written = _report(exc, stream=stream, include_locals=include_locals is not False, **options)
            return written

        def handle(exc_type, exc, fallback, builtin, args, enabled):
            if getattr(_running, "active", False):
                return builtin(*args)
            if enabled and not issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
                _running.active = True
                try:
                    if emit(exc):
                        return
                except Exception:
                    pass
                finally:
                    _running.active = False
            fallback = _active(fallback)
            if hasattr(fallback, "_beutilogs_previous"):
                return fallback(*args)
            _running.active = True
            try:
                fallback(*args)
            except Exception:
                builtin(*args)
            finally:
                _running.active = False

        def hook(exc_type, exc, tb):
            handle(exc_type, exc, previous, sys.__excepthook__, (exc_type, exc, tb),
                   not hook._beutilogs_inactive)

        def thread_hook(args):
            handle(args.exc_type, args.exc_value, previous_thread, threading.__excepthook__,
                   (args,), not thread_hook._beutilogs_inactive)

        for installed, prior in ((hook, previous), (thread_hook, previous_thread)):
            installed._beutilogs_inactive = False
            installed._beutilogs_previous = prior
        sys.excepthook = hook
        threading.excepthook = thread_hook

    def uninstall():
        with _lock:
            hook._beutilogs_inactive = thread_hook._beutilogs_inactive = True
            if sys.excepthook is hook:
                sys.excepthook = _active(previous)
            if threading.excepthook is thread_hook:
                threading.excepthook = _active(previous_thread)

    return uninstall
