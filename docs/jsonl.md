# JSONL records

Each UTF-8 newline-terminated line is one JSON object. Schema 2 preserves the
legacy `time`, `type`, `message`, `where`, `recovered_line` and `locals` fields.
Records without a `schema_version` are legacy. Readers should ignore unknown
fields. `read_records()` accepts both versions and skips malformed or incomplete lines.

| Field | Value |
| --- | --- |
| `schema_version`, `event_id` | Integer 2 and a UUID string |
| `time`, `severity` | UTC ISO 8601 and an application-defined severity |
| `where` | Selected frame or null. Frame fields include file, line, function, source, context and location confidence |
| `recovered_line` | Original reported line when the instruction offset yields a different line, otherwise null |
| `frames` | Traceback frames in calling order |
| `exception_chain` | Parent-linked edges and nodes for explicit causes, visible contexts and group members, with references for repeated exceptions. Up to 64 entries, with `exception_chain_truncated` set when additional entries were omitted |
| `locals` | Redacted display strings by name. Empty on disk unless requested |
| `explanation` | Local rule output or null |
| `tags` | Application-provided JSON-compatible metadata |
| `fingerprint` | SHA-256 of exception identity, selected location and message with hexadecimal addresses normalized |

`log(..., max_bytes=..., backups=...)` rotates numbered backups within one
process. Use distinct paths per worker if multiple processes require rotation.
Write failures emit a short message to original stderr and the returned record
includes `write_error`. New files use owner-only permissions where supported.
Existing permissions are inherited from the file and filesystem. Custom
patterns match local names and dictionary keys. Arbitrary string contents,
exception messages, file paths, tags and source text can contain confidential
information. Disabling locals is the safest default for persistent logs.
