"""Local, rule-based explanations."""

import builtins


_RULES = {
    "KeyError": (
        "A mapping lookup failed.",
        "The key may be missing, misspelled, or represented by a different type.",
        "Inspect the mapping's available keys and the value used for the lookup.",
    ),
    "IndexError": (
        "A sequence position may be out of range.",
        "The sequence may be empty, or the index may be off by one.",
        "Compare the index with the sequence length immediately before access.",
    ),
    "TypeError": (
        "An operation received an unsupported type or call signature.",
        "A caller may have passed an unexpected type or the wrong arguments.",
        "Compare the concrete arguments with the expected types and signature.",
    ),
    "ValueError": (
        "An operation rejected a value.",
        "The value may be malformed or outside an accepted range.",
        "Inspect the input and the operation's format and boundary constraints.",
    ),
    "AttributeError": (
        "Attribute lookup failed.",
        "The object may be an unexpected type or the attribute name may be misspelled.",
        "Check the object's actual type and how the attribute should be initialized.",
    ),
    "NameError": (
        "A name could not be resolved.",
        "A name may be misspelled, unbound in this branch, or outside the current scope.",
        "Check the spelling, imports, and assignments before the selected frame.",
    ),
    "ImportError": (
        "Python could not complete an import.",
        "Dependency versions, missing exports, or circular imports may be involved.",
        "Check the active interpreter and the earliest import failure in the chain.",
    ),
    "ModuleNotFoundError": (
        "Python could not find a module.",
        "The package may be missing from the active environment or Python's import path.",
        "Verify the interpreter and package installation in the same shell.",
    ),
    "FileNotFoundError": (
        "A filesystem path could not be found.",
        "A relative path, missing directory, or unavailable mount may be involved.",
        "Check the working directory and each component of the path.",
    ),
    "PermissionError": (
        "The operating system denied an operation.",
        "Ownership, filesystem permissions, or sandbox restrictions may be involved.",
        "Check access using the same user and runtime environment.",
    ),
    "ZeroDivisionError": (
        "An arithmetic operation encountered a zero divisor.",
        "Input, rounding, or an empty aggregate may have produced zero.",
        "Trace the divisor back to its source and check zero inputs.",
    ),
    "AssertionError": (
        "An assertion or explicit invariant check failed.",
        "The expected state and actual data may differ.",
        "Read the check and inspect the data that reached it.",
    ),
    "TimeoutError": (
        "An operation exceeded its time limit.",
        "A slow dependency, short deadline, or exhausted resource may be involved.",
        "Compare observed latency with the configured deadline and retry behavior.",
    ),
    "ConnectionError": (
        "A connection could not be established or was interrupted.",
        "An unavailable service, wrong endpoint, or transient network failure may be involved.",
        "Check the endpoint, service state, and lower-level errors in the chain.",
    ),
}


def explain(exc, where):
    for kind in type(exc).__mro__:
        if kind.__name__ in _RULES and kind is getattr(builtins, kind.__name__, None):
            meaning, possible_cause, suggestion = _RULES[kind.__name__]
            return {
                "meaning": meaning,
                "evidence": (f"Selected traceback frame: {where['function']} at line {where['line']}."
                             if where else "This exception has no traceback frame."),
                "possible_causes": [possible_cause],
                "suggestions": [suggestion],
            }
    return None
