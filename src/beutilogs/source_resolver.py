"""Resolve traceback locations using the saved instruction offset."""

import linecache
import os
import stat
import sys
import tokenize


def _true_lineno(code, offset, fallback):
    if offset >= 0:
        for start, end, line in code.co_lines():
            if line and start <= offset < end:
                return line
    return fallback


class SourceResolver:
    def __init__(self):
        self.files = {}

    def _readlines(self, filename):
        if filename not in self.files:
            self.files[filename] = self._read(filename)
        return self.files[filename]

    @staticmethod
    def _read(filename):
        if filename.startswith("<"):
            return linecache.getlines(filename)
        try:
            metadata = os.stat(filename)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 2_000_000:
                return []
            with tokenize.open(filename) as source:
                return source.read(2_000_001).split("\n")
        except (OSError, SyntaxError, UnicodeError):
            return []

    def _readline(self, filename, line):
        lines = self._readlines(filename)
        return lines[line - 1].rstrip("\r\n") if 0 < line <= len(lines) else ""

    def locate(self, tb):
        code = tb.tb_frame.f_code
        path = code.co_filename
        line = _true_lineno(code, tb.tb_lasti, tb.tb_lineno)
        source = self._readline(path, line)
        confidence = "unverified"
        if not source.strip() or source.lstrip().startswith("#"):
            source = ""
            confidence = "uncertain"
        elif not path.startswith("<"):
            module = tb.tb_frame.f_globals.get("__name__")
            module_file = tb.tb_frame.f_globals.get("__file__")
            if module and module_file and os.path.abspath(module_file) == os.path.abspath(path):
                current_module = sys.modules.get(module)
                cached = getattr(current_module, "__cached__", None)
                try:
                    if cached and os.stat(path).st_mtime_ns > os.stat(cached).st_mtime_ns:
                        source = ""
                        confidence = "uncertain"
                except (OSError, TypeError):
                    pass
        context = [] if not source else [
            {"line": index, "source": self._readline(path, index)}
            for index in range(max(1, line - 2), min(line + 2, len(self._readlines(path))) + 1)
        ]
        return {
            "file": path, "line": line, "function": code.co_name, "source": source,
            "location_confidence": confidence, "context": context,
        }
