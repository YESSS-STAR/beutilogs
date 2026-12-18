"""Optional standard-library logging handler."""

import logging
import threading

from .api import log, report

_emitting = threading.local()


class BeutilogsHandler(logging.Handler):
    """Route exception-bearing records to beutilogs alongside existing handlers."""

    def __init__(self, path=None, *, stream=None, include_locals=False, **options):
        super().__init__()
        self.path = path
        self.stream = stream
        self.options = dict(options, include_locals=include_locals)

    def emit(self, record):
        if not record.exc_info or record.exc_info[1] is None:
            return
        if getattr(_emitting, "active", False) or getattr(record, "_beutilogs_emitted", False):
            return
        _emitting.active = True
        record._beutilogs_emitted = True
        try:
            if self.path is None:
                report(record.exc_info[1], stream=self.stream, **self.options)
            else:
                log(record.exc_info[1], self.path, stream=self.stream,
                    severity=record.levelname.lower(), **self.options)
        except Exception:
            self.handleError(record)
        finally:
            _emitting.active = False
