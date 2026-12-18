import { execFile } from 'node:child_process';
import { runTests } from '@vscode/test-electron';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { promisify } from 'node:util';
import * as path from 'node:path';

async function main() {
    const root = await mkdtemp(path.join(tmpdir(), 'beutilogs-host-'));
    const user = await mkdtemp(path.join(tmpdir(), 'beutilogs-user-'));
    const extensions = await mkdtemp(path.join(tmpdir(), 'beutilogs-extensions-'));
    try {
        await writeFile(path.join(root, 'app.py'), 'def boom():\n    return {}["key"]\n');
        await promisify(execFile)(process.env.BEUTILOGS_PYTHON ?? 'python', ['-c', [
            'import beutilogs, app',
            'try: app.boom()',
            'except KeyError as error: beutilogs.log(error, "beutilogs.jsonl", console=False)',
        ].join('\n')], {
            cwd: root, env: { ...process.env, PYTHONPATH: path.resolve(__dirname, '../../../src') },
        });
        await runTests({
            version: '1.96.4',
            vscodeExecutablePath: process.env.BEUTILOGS_VSCODE_EXECUTABLE,
            extensionDevelopmentPath: path.resolve(__dirname, '../..'),
            extensionTestsPath: path.join(__dirname, 'host.js'),
            launchArgs: [root, '--disable-workspace-trust', '--skip-welcome', '--disable-gpu',
                '--user-data-dir', user, '--extensions-dir', extensions,
                ...(process.env.BEUTILOGS_TEST_NO_SANDBOX === '1' ? ['--no-sandbox'] : [])],
        });
    } finally {
        await Promise.all([root, user, extensions].map(directory => rm(directory, { recursive: true, force: true })));
    }
}

main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
