# Contributing

Clone `https://github.com/YESSS-STAR/beutilogs.git` and branch from `main`.
Use Python 3.10+ and Node 22 or 24. In a Python virtual environment, run
`python -m pip install -e . pytest pytest-cov build twine` and
`python -m pytest --cov=beutilogs`.

In `vscode-extension`, run `npm ci`, `npm run lint`, `npm test` and
`npm run test:host`. On a headless Linux host, use
`xvfb-run -a npm run test:host`. You can set `BEUTILOGS_VSCODE_EXECUTABLE` to
the path of an installed VS Code executable. Run `npm run compile` and then
`code --extensionDevelopmentPath="$PWD"` from the extension directory to try
a development host against a real workspace.

For explanation rules, add an entry in `src/beutilogs/explanations.py` with
the meaning, possible causes and an investigation step. Add a focused test and
avoid treating exception type alone as evidence of the cause.

Open a pull request with motivation, compatibility implications, and the
commands and platforms you tested. Share synthetic exceptions and omit logs
containing private data.
