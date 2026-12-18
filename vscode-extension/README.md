# beutilogs — Python Error Inspector

Browse Python exception logs in a native VS Code explorer. The extension runs
locally in the workspace extension host and sends no telemetry or file data.

## Install and generate an error

1. Download the universal VSIX from the [beutilogs releases](https://github.com/YESSS-STAR/beutilogs/releases).
2. Open **Extensions → … → Install from VSIX** and select the file.
3. Open and trust your Python project. In its virtual environment, run
   `python -m pip install beutilogs` when available, or install the release wheel.
4. Save and run the following script from the workspace root.

```python
import beutilogs

beutilogs.install(path="beutilogs.jsonl")

def main():
    values = [1, 2, 3]
    print(values[99])

if __name__ == "__main__":
    main()
```

Open the beutilogs activity bar view. Expand the error group and select the
occurrence to open the Python file and the read-only detail view. The extension
reads JSONL written by Python processes you configure.

In PowerShell, run
`code --install-extension "$env:USERPROFILE\Downloads\beutilogs-0.1.0.vsix"`.
On Linux or macOS, use
`code --install-extension ~/Downloads/beutilogs-0.1.0.vsix`.
On macOS, enable the CLI from the Command Palette with **Shell Command: Install
'code' command in PATH**. On Windows, enable the installer’s PATH option and
reopen PowerShell. On Linux, use the CLI supplied by your editor package.
VSCodium desktop can install the same package with **Install from VSIX** or
`codium --install-extension beutilogs-0.1.0.vsix`.

## Explore and filter

Search by text or use filters such as `type:KeyError file:users.py count:2`,
`message:"missing user"`, `function:get_user`, `severity:warning`,
`time:2026-12`, or `fingerprint:abc`. Group counts reflect retained records.
Use **Copy Error Report** to copy the message, traceback, path, JSON or Markdown.
**Export Errors** writes the filtered index to JSONL. **Clear Displayed Errors**
and **Dismiss Error** affect the current view without editing the source logs.

The Problems panel shows valid-location records appended to a monitored file
after that file was first indexed. Existing records load as history. Use
`beutilogs.diagnostics` and `beutilogs.notifications` to control these behaviors.
The extension reads up to the last 8 MiB on first discovery or replacement,
skips lines larger than 256 KiB, and bounds the index by record count and bytes.
Temporary reads are retried. See **Output → beutilogs** for read failures.

## Configure paths

Set `beutilogs.logFiles` to workspace-relative paths or globs. Default paths are
`beutilogs.jsonl` and `logs/beutilogs.jsonl`. Use slash separators in glob patterns.
For container paths recorded in the log, configure a mapping such as:

```json
{
  "beutilogs.logFiles": ["logs/*.jsonl"],
  "beutilogs.pathMappings": { "/app": ".", "C:\\remote\\project": "." }
}
```

Mapped sources must resolve inside the trusted workspace. For Remote SSH, WSL
or Dev Containers, open the project through VS Code Remote and install the
extension into that workspace host. Write logs to a directory visible to that
host. A mount shared with the workspace can carry logs from another container.

## Bazzite and Flatpak

On Bazzite, a native desktop editor can read workspace files available to your
user. For a Flatpak editor, open a project directory that the sandbox can
access. To grant access to a specific additional directory for the VS Code
Flatpak, run `flatpak override --user --filesystem="$HOME/projects"
com.visualstudio.code` and restart the editor. Substitute your directory and
the application ID reported by `flatpak list --app`. Keep your log in that
workspace. A Python virtual environment can run from a host terminal or a
development container if the editor sandbox lacks the interpreter. Host and
container paths still need a visible mount and, when necessary, a path mapping.

## Troubleshooting

- If no records appear, verify the Python process produced a complete JSONL
  line in a configured workspace path. Use **Refresh Logs** after editing settings.
- If a source is missing, verify the logged path and line number and use a path
  mapping for a different runtime root. Generated code may have only a line number.
- Review reports before copying or exporting. The Python redaction rules apply
  to captured locals. Messages, snippets and legacy logs may contain sensitive data.
