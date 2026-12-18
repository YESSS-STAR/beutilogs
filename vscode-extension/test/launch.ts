import { runTests } from '@vscode/test-electron';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import * as path from 'node:path';

async function main() {
    const root = await mkdtemp(path.join(tmpdir(), 'beutilogs-host-'));
    const user = await mkdtemp(path.join(tmpdir(), 'beutilogs-user-'));
    const extensions = await mkdtemp(path.join(tmpdir(), 'beutilogs-extensions-'));
    try {
        await writeFile(path.join(root, 'app.py'), 'def boom():\n    return {}["key"]\n');
        await runTests({
            version: '1.96.4',
            vscodeExecutablePath: process.env.BEUTILOGS_VSCODE_EXECUTABLE,
            extensionDevelopmentPath: path.resolve(__dirname, '../..'),
            extensionTestsPath: path.join(__dirname, 'host.js'),
            launchArgs: [root, '--disable-workspace-trust', '--skip-welcome', '--disable-gpu',
                '--user-data-dir', user, '--extensions-dir', extensions],
        });
    } finally {
        await Promise.all([root, user, extensions].map(directory => rm(directory, { recursive: true, force: true })));
    }
}

main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
