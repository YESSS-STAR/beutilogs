"""Local, rule-based explanations."""

import builtins


_RULES = {
    "KeyError": ("A mapping lookup failed.", "Check the available keys and how the lookup key was produced."),
    "IndexError": ("A sequence position may be out of range.", "Check the index, sequence length, and empty inputs."),
    "TypeError": ("An operation received an unsupported type or call signature.", "Compare the arguments with the expected types and signature."),
    "ValueError": ("A value was rejected.", "Check input constraints, format, and boundary values."),
    "AttributeError": ("Attribute lookup failed.", "Check the object's actual type and attribute spelling."),
    "NameError": ("A name could not be resolved.", "Check spelling, imports, and the name's scope."),
    "ImportError": ("Python could not complete an import.", "Check the interpreter, dependency versions, and circular imports."),
    "ModuleNotFoundError": ("Python could not find a module.", "Check the active environment and import path."),
    "FileNotFoundError": ("A filesystem path could not be found.", "Check the working directory, path components, and mounts."),
    "PermissionError": ("An operation was denied.", "Check ownership, permissions, and sandbox restrictions."),
    "ZeroDivisionError": ("An arithmetic operation had a zero divisor.", "Trace the divisor back to its source and check zero inputs."),
    "AssertionError": ("An assertion or explicit invariant check failed.", "Read the check and inspect the data that reached it."),
    "TimeoutError": ("An operation exceeded its time limit.", "Check latency, configured deadlines, and resource saturation."),
    "ConnectionError": ("A connection could not be established or was interrupted.", "Check the endpoint, service state, and network connectivity."),
}


def explain(exc, where):
    for kind in type(exc).__mro__:
        if kind.__name__ in _RULES and kind is getattr(builtins, kind.__name__, None):
            meaning, suggestion = _RULES[kind.__name__]
            return {
                "meaning": meaning,
                "evidence": (f"Selected traceback frame: {where['function']} at line {where['line']}."
                             if where else "This exception has no traceback frame."),
                "possible_causes": [suggestion],
                "suggestions": ["Review the selected frame and the callers in the full traceback.", suggestion],
            }
    return None
