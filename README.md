# beutilogs

![beutilogs banner](docs/assets/banner.svg)

[![CI](https://github.com/YESSS-STAR/beutilogs/actions/workflows/ci.yml/badge.svg)](https://github.com/YESSS-STAR/beutilogs/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/beutilogs)](https://pypi.org/project/beutilogs/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![VSIX releases](https://img.shields.io/github/v/release/YESSS-STAR/beutilogs?label=VSIX%20releases)](https://github.com/YESSS-STAR/beutilogs/releases)

Inspect Python exceptions in your terminal or in VS Code. The Python library
adds source context, configurable entry-point hooks, and structured JSONL logging.
The editor extension groups recurring errors and takes you to the recorded source.

## Quick start

Create a virtual environment with `python -m venv .venv`. Activate it with
`source .venv/bin/activate` on macOS and Linux or `.\.venv\Scripts\Activate.ps1`
in PowerShell. Install the published Python package when available.

```console
python -m pip install beutilogs
python -m beutilogs
```

For development or a release candidate, install a downloaded wheel with
`python -m pip install /path/to/beutilogs-0.2.0-py3-none-any.whl`, or run
`python -m pip install .` from this checkout.

Save this as `demo.py` in your project and run `python demo.py` from its root.

```python
import beutilogs

beutilogs.install(path="beutilogs.jsonl")

def main():
    values = [1, 2, 3]
    print(values[99])

if __name__ == "__main__":
    main()
```

## Python API

| API | Behavior |
| --- | --- |
| `capture(exc=None)` | Return a formatted report for an exception or the active exception |
| `report(exc=None)` | Print the report and return its text |
| `log(exc=None, path="beutilogs.jsonl")` | Append a structured record and optionally print it |
| `install(path=None)` | Install main-thread and thread hooks and return a restorative callable |
| `@watch` | Report exceptions crossing a function, coroutine, or generator boundary |
| `BeutilogsHandler` | Add reporting to a stdlib logger for records carrying `exc_info` |
| `read_records(path)` | Read complete legacy and v2 JSONL records |

The selected application frame helps orient the investigation. The report keeps
traceback frames and chain information, including exception-group members on
Python 3.11+. A displayed source snippet comes from the current file or line
cache. Missing or known stale source is marked uncertain. Rules for common
exceptions run locally and suggest possible causes.

Disk locals are opt-in with `include_locals=True`. Terminal reports can disable
locals with `include_locals=False`. Both paths accept `LocalOptions` for depth,
size and custom sensitive-name limits. Review records before sharing them.
Exception messages, arbitrary strings, tags, source and paths can contain secrets.

## VS Code

Download the `.vsix` from [GitHub Releases](https://github.com/YESSS-STAR/beutilogs/releases).
In the Extensions view, open the **…** menu and select **Install from VSIX**.
The command line equivalent is `code --install-extension beutilogs-0.1.0.vsix`.

Open and trust the project, then click the beutilogs activity bar icon. Expand a
group and select an occurrence to inspect its details and open the source.
The extension reads files produced by explicitly instrumented Python processes.

The [extension guide](vscode-extension/README.md) covers filters, live
diagnostics, path mappings, VS Code Remote, VSCodium and Bazzite/Flatpak.

## Documentation

- [Framework and logging integration](docs/integration.md)
- [JSONL schema and migration](docs/jsonl.md)
- [Contributing and testing](CONTRIBUTING.md)
- [Release and publishing procedure](docs/releases.md)
- [Benchmark commands and results](docs/benchmarks.md)
