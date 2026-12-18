"""Terminal rendering."""

import os
import re
import shutil
import unicodedata

_RESET = "\x1b[0m"
_BOLD = "\x1b[1m"
_DIM = "\x1b[2m"
_RED = "\x1b[31m"
_YELLOW = "\x1b[33m"
_CYAN = "\x1b[36m"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")

_UNICODE_GLYPHS = {"tl": "╭", "tr": "╮", "bl": "╰", "br": "╯", "h": "─", "v": "│", "caret": "▲"}
_ASCII_GLYPHS = {"tl": "+", "tr": "+", "bl": "+", "br": "+", "h": "-", "v": "|", "caret": "^"}


def _encodable(stream) -> bool:
    """Can this stream carry the box-drawing glyphs? (cp1252 consoles cannot.)"""
    encoding = getattr(stream, "encoding", None)
    if not encoding:
        return True  # e.g. io.StringIO - holds any str
    try:
        "╭─▲│╰╯".encode(encoding)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _width(text: str) -> int:
    visible = _ANSI.sub("", text)
    if visible.isascii():
        return len(visible)
    return sum(0 if unicodedata.combining(char) else
               2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
               for char in visible)


def _box(title: str, lines, color: bool, chars: dict) -> str:
    width = max([_width(title) + 1] + [_width(l) for l in lines] + [0])
    head = chars["h"] * (width - _width(title))
    top = (
        f"{_DIM}{chars['tl']}{chars['h']} {_RESET}{_BOLD}{title}{_RESET}{_DIM} {head}{chars['tr']}{_RESET}"
        if color
        else f"{chars['tl']}{chars['h']} {title} {head}{chars['tr']}"
    )
    body = []
    for line in lines:
        pad = " " * (width - _width(line))
        if color:
            body.append(f"{_DIM}{chars['v']}{_RESET} {line}{pad} {_DIM}{chars['v']}{_RESET}")
        else:
            body.append(f"{chars['v']} {line}{pad} {chars['v']}")
    bottom = (
        f"{_DIM}{chars['bl']}{chars['h'] * (width + 2)}{chars['br']}{_RESET}"
        if color
        else f"{chars['bl']}{chars['h'] * (width + 2)}{chars['br']}"
    )
    return "\n".join([top, *body, bottom])


def _colors(enabled: bool) -> dict:
    if not enabled:
        return {k: "" for k in ("reset", "bold", "dim", "red", "yellow", "cyan")}
    return {
        "reset": _RESET,
        "bold": _BOLD,
        "dim": _DIM,
        "red": _RED,
        "yellow": _YELLOW,
        "cyan": _CYAN,
    }


def _tty(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


def _clean(value):
    return "".join(char if char in "\n\t" or char.isprintable()
                   else f"\\u{ord(char):04x}" for char in value).expandtabs(4)


def _clip(value, width):
    result = []
    cells = 0
    for char in value:
        size = _width(char)
        if cells + size > width - 3:
            return "".join(result) + "..."
        result.append(char)
        cells += size
    return value


def render(data, *, color, unicode):
    color = bool(color) and not os.environ.get("NO_COLOR")
    chars = _UNICODE_GLYPHS if unicode else _ASCII_GLYPHS
    palette = _colors(color)
    width = max(24, min(120, shutil.get_terminal_size(fallback=(100, 24)).columns - 4))
    title = "beutilogs | " + _clean(data["type"])
    if _width(title) >= width:
        title = _clip(title, width - 1)
    lines = [_clean(data["type"]), *_clean(data["message"]).splitlines()]
    where = data["where"]
    if where:
        path = where["file"]
        if os.path.isabs(path):
            try:
                path = os.path.relpath(path)
            except (OSError, ValueError):
                pass
        label = f"bug here (selected frame) -> {_clean(path)}:{where['line']} in {_clean(where['function'])}()"
        if _width(label) <= width:
            lines.append(label)
        else:
            lines.extend(["Selected traceback frame", _clean(path),
                          f"Line {where['line']} in {_clean(where['function'])}()"])
    lines = [_clip(line, width) if _width(line) > width else line for line in lines]
    lines[0] = palette["red"] + palette["bold"] + lines[0] + palette["reset"]
    output = [_box(title, lines, color, chars)]
    if where:
        if where["source"]:
            for entry in where["context"]:
                marker = chars["caret"] if entry["line"] == where["line"] else " "
                output.append(f"{marker} {entry['line']:>4} | {_clean(entry['source'])}")
            output.append("Source shown from the current file or line cache (unverified).")
        else:
            output.append("<source unavailable at the recorded line (location uncertain)>")
        if data["recovered_line"] is not None:
            output.append(f"Instruction offset maps traceback line {data['recovered_line']} to {where['line']}.")
        if data["locals"]:
            output.append("locals:")
            output.extend(f"  {_clean(name)} = {_clean(value)}" for name, value in data["locals"].items())
    if data["explanation"]:
        output.append(f"Suggested investigation: {data['explanation']['suggestions'][0]}")
    if len(data["frames"]) > 1 or data["exception_chain"]:
        output.append("traceback (full chain):")
        output.extend(_frame_lines(data["frames"]))
        for node in data["exception_chain"]:
            if "reference" in node:
                output.append(f"  {node['relation']} of #{node['parent']}: see #{node['reference']}")
                continue
            output.append(f"  #{node['id']} {node['relation']} of #{node['parent']}: "
                          f"{_clean(node['type'])}: {_clean(node['message'])}")
            output.extend(_frame_lines(node["frames"]))
    if data.get("exception_chain_truncated"):
        output.append("Additional exception-chain entries were omitted (64-entry limit).")
    return "\n".join(output)


def _frame_lines(frames):
    for frame in frames:
        yield f"  {_clean(frame['file'])}:{frame['line']} in {_clean(frame['function'])}()"
        if frame["source"]:
            yield f"    {_clean(frame['source']).lstrip()}"
