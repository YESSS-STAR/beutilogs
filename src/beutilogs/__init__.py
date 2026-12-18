"""Python exception reports and structured JSONL logging."""

from .api import capture, log, read_records, report
from .decorators import watch
from .hooks import install
from .logging import BeutilogsHandler
from .redaction import LocalOptions

__version__ = "0.2.0"
__all__ = [
    "report", "capture", "log", "install", "watch", "read_records",
    "BeutilogsHandler", "LocalOptions",
]
