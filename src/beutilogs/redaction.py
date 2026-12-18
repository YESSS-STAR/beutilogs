"""Bounded inspection of built-in values without calling user-defined repr."""

import re
from dataclasses import dataclass
from itertools import islice


@dataclass(frozen=True)
class LocalOptions:
    max_variables: int = 12
    max_length: int = 240
    max_depth: int = 3
    max_items: int = 8
    sensitive_patterns: tuple[str, ...] = ()

    def __post_init__(self):
        for value, maximum in zip(
            (self.max_variables, self.max_length, self.max_depth, self.max_items),
            (100, 4096, 8, 32),
        ):
            if type(value) is not int or not 0 <= value <= maximum:
                raise ValueError(f"local inspection limit must be between 0 and {maximum}")
        for pattern in self.sensitive_patterns:
            re.compile(pattern)


_DEFAULT = r"password|passwd|secret|token|api[_-]?key|authorization|credential|private[_-]?key|cookie"
DEFAULT_LOCALS = LocalOptions()


def inspect_locals(frame, options):
    patterns = tuple(re.compile(pattern, re.I) for pattern in (_DEFAULT, *options.sensitive_patterns))

    def sensitive(name):
        return any(pattern.search(name) for pattern in patterns)
    active = set()

    def render(value, depth, budget):
        kind = type(value)
        if budget <= 0:
            return ""
        if kind is str or kind is bytes:
            return repr(value[:budget])[:budget] + ("..." if len(value) > budget else "")
        if kind is int and value.bit_length() > 256:
            return "<large int>"
        if kind in (int, float, complex, bool, type(None)):
            return repr(value)
        if kind not in (list, tuple, dict, set, frozenset):
            return "<object>"
        if id(value) in active:
            return "<recursive>"
        if depth >= options.max_depth:
            return "..."
        pairs = {list: ("[", "]"), tuple: ("(", ")"), dict: ("{", "}"),
                 set: ("{", "}"), frozenset: ("frozenset({", "})")}
        left, right = pairs[kind]
        parts = []
        active.add(id(value))
        try:
            entries = value.items() if kind is dict else value
            for entry in islice(entries, options.max_items):
                if budget <= 0:
                    break
                if kind is dict:
                    key, item = entry
                    hidden = type(key) not in (str, int, float, bool, type(None))
                    if type(key) is str:
                        hidden = len(key) > options.max_length or sensitive(key)
                    part = ("<key>" if hidden and type(key) is not str else
                            render(key, depth + 1, budget))
                    part += ": " + ("<redacted>" if hidden else render(item, depth + 1, budget))
                else:
                    part = render(entry, depth + 1, budget)
                parts.append(part)
                budget -= len(part) + 2
            if len(value) > len(parts):
                parts.append("...")
        finally:
            active.remove(id(value))
        suffix = "," if kind is tuple and len(value) == 1 and parts != ["..."] else ""
        return left + ", ".join(parts) + suffix + right

    result = {}
    for name, value in islice(frame.f_locals.items(), options.max_variables):
        try:
            representation = ("<redacted>" if sensitive(name) else
                              render(value, 0, options.max_length))
        except Exception:
            representation = "<unavailable>"
        limit = options.max_length
        result[name] = (representation if len(representation) <= limit else
                        representation[:max(0, limit - 3)] + "..."[:limit])
    return result
