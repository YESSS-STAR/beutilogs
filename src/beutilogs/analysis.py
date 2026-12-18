"""Extract structured exception data and select an application frame."""

import hashlib
import json
import os
import re
import sys
import sysconfig

from .explanations import explain
from .redaction import inspect_locals
from .source_resolver import SourceResolver

try:
    _GROUP = BaseExceptionGroup
except NameError:
    _GROUP = ()

_LIBRARY_ROOTS = tuple({os.path.normcase(os.path.abspath(path)) for key, path in
                        sysconfig.get_paths().items()
                        if key in ("stdlib", "platstdlib", "purelib", "platlib")})
_PACKAGE_ROOT = os.path.normcase(os.path.dirname(__file__))


def message(exc):
    try:
        return str(exc)
    except BaseException:
        return "<exception message unavailable>"


def _within(filename, directory):
    return filename == directory or filename.startswith(directory.rstrip(os.sep) + os.sep)


def analyse(exc, *, include_locals, local_options, application_dirs, application_modules,
            explanations):
    sources = SourceResolver()
    directories = tuple(os.path.normcase(os.path.abspath(path)) for path in application_dirs)

    def frames(error):
        items = []
        tb = error.__traceback__
        while tb is not None:
            frame = tb.tb_frame
            path = frame.f_code.co_filename
            absolute = os.path.normcase(os.path.abspath(path))
            module = frame.f_globals.get("__name__")
            explicit = any(_within(absolute, root) for root in directories) or (
                isinstance(module, str) and any(module == prefix or module.startswith(prefix + ".")
                                                for prefix in application_modules))
            internal = path.startswith("<frozen") or _within(absolute, _PACKAGE_ROOT)
            app = explicit if directories or application_modules else (
                not internal and not any(_within(absolute, root) for root in _LIBRARY_ROOTS))
            info = sources.locate(tb)
            info["application"] = app
            quality = 2 if app else 0 if internal else 1
            items.append((quality, info, tb))
            tb = tb.tb_next
        return items

    primary = frames(exc)
    selected = max(reversed(primary), key=lambda item: item[0], default=None)
    where = selected[1] if selected else None
    recovered = selected[2].tb_lineno if selected and selected[2].tb_lineno != where["line"] else None
    variables = inspect_locals(selected[2].tb_frame, local_options) if selected and include_locals else {}
    chain = []
    truncated = False
    seen = {id(exc): 0}
    pending = [(exc, 0)]
    while pending:
        current, parent = pending.pop()
        edges = []
        if current.__cause__ is not None:
            edges.append(("cause", current.__cause__))
        elif current.__context__ is not None and not current.__suppress_context__:
            edges.append(("context", current.__context__))
        if isinstance(current, _GROUP):
            truncated |= len(current.exceptions) > 64
            edges.extend(("group", child) for child in current.exceptions[:64])
        for relation, child in edges:
            if len(chain) >= 64:
                truncated = True
                break
            index = len(chain) + 1
            reference = seen.get(id(child))
            if reference is not None:
                chain.append({"parent": parent, "relation": relation, "reference": reference})
                continue
            seen[id(child)] = index
            chain.append({"id": index, "parent": parent, "relation": relation,
                          "type": type(child).__name__, "message": message(child),
                          "frames": [info for _, info, _ in frames(child)]})
            pending.append((child, index))

    detail = message(exc)
    normalized = re.sub(r"\b0x[\da-fA-F]+\b", "<address>", detail)
    location = [where[key] for key in ("file", "line", "function")] if where else None
    fingerprint = hashlib.sha256(json.dumps(
        [type(exc).__module__, type(exc).__qualname__, location, normalized], ensure_ascii=True,
    ).encode("ascii")).hexdigest()
    return {
        "type": type(exc).__name__, "message": detail, "where": where, "recovered_line": recovered,
        "locals": variables, "frames": [info for _, info, _ in primary], "exception_chain": chain,
        "exception_chain_truncated": truncated,
        "fingerprint": fingerprint, "explanation": explain(exc, where) if explanations else None,
    }


def current_exception(exc):
    return sys.exc_info()[1] if exc is None else exc
