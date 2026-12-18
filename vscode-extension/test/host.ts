import assert from 'node:assert/strict';
import { appendFile, readFile, rename, writeFile } from 'node:fs/promises';
import * as path from 'node:path';
import * as vscode from 'vscode';

const pause = (milliseconds: number) => new Promise(resolve => setTimeout(resolve, milliseconds));

async function until(condition: () => boolean) {
    for (let attempt = 0; attempt < 80; attempt++) {
        if (condition()) {
            return;
        }
        await pause(150);
    }
    assert.ok(condition(), 'Expected editor state did not arrive');
}

export async function run() {
    const extension = vscode.extensions.getExtension('yesss-star.beutilogs');
    assert.ok(extension);
    await extension.activate();
    const folder = vscode.workspace.workspaceFolders?.[0];
    assert.ok(folder);
    const log = path.join(folder.uri.fsPath, 'beutilogs.jsonl');
    const uri = vscode.Uri.joinPath(folder.uri, 'app.py');
    const record = JSON.parse((await readFile(log, 'utf8')).trim());
    assert.equal(record.schema_version, 2);
    assert.equal(record.type, 'KeyError');
    const line = JSON.stringify(record) + '\n';
    await writeFile(log, 'invalid\n');
    await vscode.commands.executeCommand('beutilogs.refresh');
    await appendFile(log, line);
    await until(() => vscode.languages.getDiagnostics(uri).some(diagnostic => diagnostic.source === 'beutilogs'));
    await vscode.commands.executeCommand('beutilogs.openLatest');
    assert.equal(vscode.window.visibleTextEditors.find(editor => editor.document.uri.toString() === uri.toString())
        ?.selection.start.line, 1);
    assert.ok(vscode.workspace.textDocuments.some(document => document.uri.scheme === 'beutilogs-detail' &&
        document.getText().includes("KeyError: 'key'")));
    await vscode.workspace.getConfiguration('beutilogs').update('diagnostics', false, vscode.ConfigurationTarget.Workspace);
    await until(() => !vscode.languages.getDiagnostics(uri).some(diagnostic => diagnostic.source === 'beutilogs'));
    await vscode.workspace.getConfiguration('beutilogs').update('diagnostics', true, vscode.ConfigurationTarget.Workspace);
    await rename(log, log + '.1');
    await writeFile(log, JSON.stringify({ ...record, event_id: 'second' }) + '\n');
    await vscode.commands.executeCommand('beutilogs.refresh');
    await vscode.commands.executeCommand('beutilogs.clear');
    await until(() => !vscode.languages.getDiagnostics(uri).some(diagnostic => diagnostic.source === 'beutilogs'));
}
