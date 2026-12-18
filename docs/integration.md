# Integrating beutilogs

Install into the same Python environment that runs your app. See the [README](../README.md) for source and wheel installation.

## Applications and framework boundaries

Call `beutilogs.install(path="logs/beutilogs.jsonl")` from a CLI entry point or worker process to capture uncaught main-thread and thread exceptions. Retain and call the returned function to uninstall. Calls can be undone out of order. Interrupts and system exits delegate to the prior hooks. Asyncio loop errors and framework-handled exceptions need an explicit integration.

```python
import logging
import beutilogs

logger = logging.getLogger("app")
logger.addHandler(beutilogs.BeutilogsHandler(
    "logs/beutilogs.jsonl",
    console=False,
    tags={"service": "worker"},
))

try:
    int("bad input")
except ValueError:
    logger.exception("Job failed")
```

The handler processes records with `exc_info`, coexists with ordinary handlers, and emits once per record when multiple beutilogs handlers encounter it. Choose one structured capture boundary per failure to avoid logging the same exception through both an application handler and an uncaught hook.

- [Flask](../examples/flask_app.py) preserves normal HTTP exception handling and logs unexpected errors.
- [FastAPI](../examples/fastapi_app.py) returns a generic 500 response and performs disk I/O in a worker thread.
- [Django](../examples/django_logging.py) routes request exception records through the standard logging system.
- [Asyncio and workers](../examples/worker.py) show how to log task failures and continue processing.
- [Standalone example](../examples/integration.py) shows standard logging and explicit reporting.

## Local inspection and source confidence

Pass `include_locals=False` to omit locals, or explicitly opt in with `include_locals=True` for JSONL. `LocalOptions(max_variables=12, max_length=240, max_depth=3, max_items=8, sensitive_patterns=("session_id",))` controls inspection. Custom patterns are case-insensitive regular expressions. Sensitive names include passwords, keys, secrets, cookies, tokens, authorization, and credentials. Exact built-in containers are bounded, and arbitrary objects get a generic representation.

This redaction is name-based. Secrets in exception messages, arbitrary strings, source snippets, paths, and application tags may still be present. Restrict log access and review before exporting. Newly created POSIX log files request owner-only permissions. Directory permissions and existing files follow operating-system policy.

The traceback’s saved instruction offset is used to find the runtime line. A reported line may correspond to an older version of the file. Available source is marked `unverified`. Missing or unusable source is marked `uncertain`. Displayed source is current disk or line-cache content. Frame selection favors configured application directories or module prefixes and leaves the full stack available for investigation.

## JSONL schema version 2

Each UTF-8 line is one JSON object. Legacy readers can keep using `time` (UTC ISO 8601), `type`, `message`, `where` (nullable), `recovered_line` (nullable), and `locals` (a mapping of names to display strings). `where` retains `file`, `line`, `function`, and `source` and adds confidence and source context fields. `recovered_line` records the original line only when the saved instruction offset identifies a different runtime line.

- `schema_version` is `2`. Legacy records may have no version.
- `event_id` is a per-write UUID and `fingerprint` is a deterministic hash of the exception type, selected frame, and lightly normalized message. Absolute paths can produce different fingerprints across machines.
- `severity` defaults to `error`. `tags` accepts JSON-serializable application metadata.
- `frames` lists the root exception’s frames in traceback order. `exception_chain` uses node IDs, parent IDs, and relations for causes, visible contexts, and group members. Parent `0` represents the root. Shared and cyclic nodes carry `reference`. Structured traversal is bounded to 64 chain nodes.
- `explanation` contains optional rule-based investigation guidance. It is available without a network service.

```python
for event in beutilogs.read_records("logs/beutilogs.jsonl"):
    where = event.get("where") or {}
    print(event["type"], where.get("file"), where.get("line"))
```

Set `max_bytes=5_000_000, backups=2` to rotate to `.1` and `.2`. Rotation and writes serialize within a process. Give multiple processes separate files when using rotation. A normal append requests OS append semantics. Remote filesystems and interrupted writes may require an external log collector.

Logging creates missing parent directories. If append fails, `log()` returns a `write_error` field and attempts a warning on the original stderr. Exception hooks then delegate to the prior hook. Terminal errors are reported to the original stderr where available. `log()` without an active or explicit exception still raises `RuntimeError`.
