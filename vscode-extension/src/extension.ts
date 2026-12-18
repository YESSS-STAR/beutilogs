import * as vscode from 'vscode';
import * as path from 'node:path';
import { lstat, realpath } from 'node:fs/promises';
import { Entry, Tail } from './records';
import { Model } from './model';
import { resolveSource } from './paths';

const section = 'beutilogs';
const viewId = 'beutilogs.errors';
const page = 100;
const decorationTimeout = 1800;

type Group = { entries: Entry[]; more?: number };
type Node = Group | Entry | { more: number };

function isEntry(node: Node): node is Entry {
    return 'record' in node;
}

function setting<T>(name: string, fallback: T, scope?: vscode.Uri): T {
    return vscode.workspace.getConfiguration(section, scope).get(name, fallback);
}

class Inspector implements vscode.TreeDataProvider<Node>, vscode.Disposable {
    private readonly model = new Model();
    private readonly files = new Map<string, Tail>();
    private readonly watchers: vscode.FileSystemWatcher[] = [];
    private readonly disposables: vscode.Disposable[] = [];
    private readonly changed = new vscode.EventEmitter<Node | undefined>();
    readonly onDidChangeTreeData = this.changed.event;
    private readonly diagnostics = vscode.languages.createDiagnosticCollection(section);
    private readonly decoration = vscode.window.createTextEditorDecorationType({
        isWholeLine: true, backgroundColor: new vscode.ThemeColor('editor.findMatchHighlightBackground'),
    });
    private readonly issues = vscode.window.createOutputChannel('beutilogs');
    private readonly badFiles = new Set<string>();
    private readonly details = vscode.workspace.registerTextDocumentContentProvider('beutilogs-detail', {
        provideTextDocumentContent: uri => this.detailText.get(uri.toString()) ?? '',
    });
    private readonly detailText = new Map<string, string>();
    private readonly view = vscode.window.createTreeView(viewId, { treeDataProvider: this, showCollapseAll: true });
    private filter = '';
    private limit = page;
    private timer?: NodeJS.Timeout;
    private poll?: NodeJS.Timeout;
    private highlight?: NodeJS.Timeout;
    private running?: Promise<void>;
    private rerun = false;
    private stopped = false;
    private latest?: Entry;
    private detailSequence = 0;

    constructor() {
        const command = (name: string, run: (...args: any[]) => unknown) => {
            this.disposables.push(vscode.commands.registerCommand(`${section}.${name}`, run));
        };
        command('openExplorer', () => vscode.commands.executeCommand(`${viewId}.focus`));
        command('refresh', () => this.refresh());
        command('openLatest', () => this.open(this.model.latest()));
        command('open', (entry: Entry) => this.open(entry));
        command('copyReport', (entry?: Entry) => this.copy(entry));
        command('export', () => this.export());
        command('clear', () => { this.model.clear(); this.latest = undefined; this.update(); });
        command('dismiss', (entry?: Entry) => {
            if (entry && isEntry(entry)) {
                this.model.remove(entry.id);
                if (this.latest?.id === entry.id) {
                    this.latest = undefined;
                }
                this.update();
            }
        });
        command('configure', () => vscode.commands.executeCommand('workbench.action.openSettings', '@ext:yesss-star.beutilogs'));
        command('gettingStarted', () => this.showText('getting-started', onboarding));
        command('filter', async () => {
            const query = await vscode.window.showInputBox({
                value: this.filter, prompt: 'Search errors or use type:, file:, function:, severity:, time:, fingerprint:, message:, count:',
                placeHolder: 'type:KeyError count:2',
            });
            if (query !== undefined) {
                this.filter = query;
                this.limit = page;
                this.update();
            }
        });
        command('more', () => { this.limit += page; this.update(); });
        this.disposables.push(vscode.workspace.onDidChangeConfiguration(event => {
            if (event.affectsConfiguration(section)) {
                this.configureWatchers();
                void this.refresh();
            }
        }), vscode.workspace.onDidChangeWorkspaceFolders(() => {
            this.configureWatchers();
            void this.refresh();
        }), vscode.workspace.onDidGrantWorkspaceTrust(() => {
            this.configureWatchers();
            void this.refresh();
        }));
        this.configureWatchers();
    }

    private roots() {
        return vscode.workspace.isTrusted
            ? (vscode.workspace.workspaceFolders ?? []).filter(folder => path.isAbsolute(folder.uri.fsPath))
            : [];
    }

    private patterns(folder: vscode.WorkspaceFolder) {
        return setting('logFiles', ['beutilogs.jsonl', 'logs/beutilogs.jsonl'], folder.uri)
            .slice(0, 10).filter(pattern => typeof pattern === 'string' && !path.isAbsolute(pattern) &&
                !pattern.includes('\\') && !pattern.split('/').includes('..'));
    }

    private configureWatchers() {
        for (const watcher of this.watchers.splice(0)) {
            watcher.dispose();
        }
        clearInterval(this.poll);
        if (!setting('live', true)) {
            return;
        }
        const roots = this.roots();
        for (const folder of roots) {
            const patterns = this.patterns(folder);
            if (!patterns.length) {
                continue;
            }
            const watcher = vscode.workspace.createFileSystemWatcher(
                new vscode.RelativePattern(folder, `{${[...patterns, '__beutilogs_unused__'].join(',')}}`));
            this.watchers.push(watcher);
            watcher.onDidChange(() => this.schedule());
            watcher.onDidCreate(() => this.schedule());
            watcher.onDidDelete(() => this.schedule());
        }
        if (roots.length) {
            this.poll = setInterval(() => this.schedule(), 5000);
        }
    }

    private schedule() {
        if (this.stopped) {
            return;
        }
        clearTimeout(this.timer);
        this.timer = setTimeout(() => void this.refresh(), 200);
    }

    refresh() {
        if (this.stopped) {
            return Promise.resolve();
        }
        if (this.running) {
            this.rerun = true;
            return this.running;
        }
        this.running = this.scan().catch(error => {
            if (!this.stopped) {
                this.issues.appendLine(String(error));
            }
        }).finally(() => {
            this.running = undefined;
            if (this.rerun) {
                this.rerun = false;
                this.schedule();
            }
        });
        return this.running;
    }

    private async scan() {
        const discovery = new Map<string, vscode.WorkspaceFolder>();
        for (const root of this.roots()) {
            for (const pattern of this.patterns(root)) {
                const found = await vscode.workspace.findFiles(new vscode.RelativePattern(root, pattern),
                    '**/{node_modules,.git}/**', 50);
                for (const uri of found) {
                    discovery.set(uri.fsPath, root);
                    if (discovery.size >= 100) {
                        break;
                    }
                }
                if (discovery.size >= 100) {
                    break;
                }
            }
            if (discovery.size >= 100) {
                break;
            }
        }
        if (this.stopped) {
            return;
        }
        for (const file of this.files.keys()) {
            if (!discovery.has(file)) {
                this.files.delete(file);
                this.model.removeFile(file);
                this.badFiles.delete(file);
            }
        }
        const maximum = Math.min(10000, Math.max(100, setting('maxRecords', 2000)));
        let added = 0;
        for (const [file, root] of discovery) {
            if (this.stopped) {
                return;
            }
            const tail = this.files.get(file) ?? new Tail();
            try {
                const canonical = await resolveSource(root.uri.fsPath, file, {});
                if (!(await lstat(file)).isFile() || !canonical) {
                    this.files.delete(file);
                    this.model.removeFile(file);
                    continue;
                }
                await tail.read(canonical, () => this.model.removeFile(file), (record, live) => {
                    if (!this.stopped && this.model.add(record, file, root.uri.fsPath, live, maximum) && live) {
                        added++;
                    }
                });
                this.files.set(file, tail);
                this.badFiles.delete(file);
            } catch (error) {
                if (!this.stopped && !this.badFiles.has(file)) {
                    this.issues.appendLine(`Cannot read ${file}: ${String(error)}`);
                    this.badFiles.add(file);
                }
            }
        }
        if (this.stopped) {
            return;
        }
        if (added && setting('notifications', false)) {
            void vscode.window.showInformationMessage(`beutilogs received ${added} new error records.`);
        }
        this.update();
    }

    private update() {
        if (this.stopped) {
            return;
        }
        const entries = this.model.all();
        const latestTime = entries.at(-1)?.record.time;
        this.view.description = this.filter || latestTime;
        const groups = new Set(entries.map(entry => entry.group)).size;
        this.view.message = entries.length
            ? `${entries.length} indexed · ${groups} ${groups === 1 ? 'group' : 'groups'}`
            : this.files.size ? 'Waiting for complete JSONL records.' : undefined;
        this.changed.fire(undefined);
        void this.updateDiagnostics();
    }

    getChildren(node?: Node): Node[] {
        if (!node) {
            const groups = this.model.groups(this.filter);
            const rows: Node[] = groups.slice(0, this.limit).map(entries => ({ entries }));
            if (groups.length > this.limit) {
                rows.push({ more: groups.length - this.limit });
            }
            return rows;
        }
        if ('entries' in node) {
            const rows: Node[] = node.entries.slice(0, this.limit);
            if (node.entries.length > this.limit) {
                rows.push({ more: node.entries.length - this.limit });
            }
            return rows;
        }
        return [];
    }

    getTreeItem(node: Node): vscode.TreeItem {
        if ('entries' in node) {
            const [latest] = node.entries;
            const item = new vscode.TreeItem(`${latest.record.type} (${node.entries.length})`,
                vscode.TreeItemCollapsibleState.Collapsed);
            item.id = `group:${latest.group}`;
            item.description = latest.record.message.slice(0, 140);
            item.iconPath = new vscode.ThemeIcon('error');
            return item;
        }
        if (isEntry(node)) {
            const record = node.record;
            const where = record.where;
            const item = new vscode.TreeItem(where ? `${path.basename(where.file)}:${where.line}` : record.type);
            item.id = `event:${node.id}`;
            item.description = record.time ?? record.message;
            item.tooltip = record.message.slice(0, 2000);
            item.contextValue = 'beutilogsEvent';
            item.command = { command: 'beutilogs.open', title: 'Open Error', arguments: [node] };
            return item;
        }
        const item = new vscode.TreeItem(`Show more (${node.more})`);
        item.command = { command: 'beutilogs.more', title: 'Show More' };
        return item;
    }

    private async location(entry: Entry) {
        const folder = this.roots().find(root => root.uri.fsPath === entry.root);
        if (!folder || !entry.record.where) {
            return;
        }
        const resolved = await resolveSource(entry.root, entry.record.where.file,
            setting('pathMappings', {}, folder.uri));
        if (resolved) {
            return vscode.Uri.joinPath(folder.uri, ...path.relative(await realpath(entry.root), resolved).split(path.sep));
        }
    }

    private diagnosticVersion = 0;
    private async updateDiagnostics() {
        const version = ++this.diagnosticVersion;
        if (this.stopped || !setting('diagnostics', true)) {
            this.diagnostics.clear();
            return;
        }
        const items = new Map<string, [vscode.Uri, vscode.Diagnostic[]]>();
        for (const entry of this.model.all().filter(item => item.live).slice(-100)) {
            const where = entry.record.where;
            if (!where || where.location_confidence === 'uncertain') {
                continue;
            }
            try {
                const uri = await this.location(entry);
                if (this.stopped || version !== this.diagnosticVersion) {
                    return;
                }
                if (!uri) {
                    continue;
                }
                const document = await vscode.workspace.openTextDocument(uri);
                if (where.line > document.lineCount) {
                    continue;
                }
                const line = document.lineAt(where.line - 1);
                const level = entry.record.severity?.toLowerCase();
                const severity = level === 'warning' ? vscode.DiagnosticSeverity.Warning :
                    ['info', 'debug'].includes(level ?? '') ? vscode.DiagnosticSeverity.Information :
                        vscode.DiagnosticSeverity.Error;
                const diagnostic = new vscode.Diagnostic(line.range,
                    `Logged ${entry.record.type}: ${entry.record.message.slice(0, 600)}`, severity);
                diagnostic.source = section;
                const key = uri.toString();
                const batch = items.get(key) ?? [uri, []];
                batch[1].push(diagnostic);
                items.set(key, batch);
            } catch {
                // Sources can be removed while diagnostics are being rebuilt.
            }
        }
        if (!this.stopped && version === this.diagnosticVersion) {
            this.diagnostics.clear();
            this.diagnostics.set([...items.values()]);
        }
    }

    private async open(entry?: Entry) {
        const selected = entry && isEntry(entry) ? this.model.all().find(item => item.id === entry.id) : undefined;
        if (!selected) {
            void vscode.window.showInformationMessage('No beutilogs error is selected.');
            return;
        }
        this.latest = selected;
        await this.showText('error', this.report(selected), vscode.ViewColumn.Beside);
        try {
            const uri = await this.location(selected);
            if (uri && selected.record.where) {
                const document = await vscode.workspace.openTextDocument(uri);
                if (selected.record.where.line <= document.lineCount) {
                    const range = document.lineAt(selected.record.where.line - 1).range;
                    const editor = await vscode.window.showTextDocument(document, {
                        viewColumn: vscode.ViewColumn.One, selection: range,
                    });
                    editor.setDecorations(this.decoration, [range]);
                    clearTimeout(this.highlight);
                    this.highlight = setTimeout(() => editor.setDecorations(this.decoration, []), decorationTimeout);
                    return;
                }
            }
        } catch {
            // The file may have moved between validation and opening.
        }
        const choice = await vscode.window.showInformationMessage(
            'The logged location is outside this workspace, missing, or past the end of the file.',
            'Configure Path Mappings');
        if (choice) {
            await vscode.commands.executeCommand('workbench.action.openSettings', 'beutilogs.pathMappings');
        }
    }

    private async showText(name: string, content: string, column?: vscode.ViewColumn) {
        const uri = vscode.Uri.from({ scheme: 'beutilogs-detail', path: `/${name}.txt`, query: String(++this.detailSequence) });
        this.detailText.set(uri.toString(), content);
        let document: vscode.TextDocument;
        try {
            document = await vscode.workspace.openTextDocument(uri);
        } finally {
            this.detailText.delete(uri.toString());
        }
        await vscode.window.showTextDocument(document, { viewColumn: column, preserveFocus: Boolean(column), preview: true });
    }

    private report(entry: Entry) {
        const record = entry.record;
        const count = this.model.all().filter(item => item.group === entry.group).length;
        const where = record.where;
        const location = where ? [
            `${where.file}:${where.line}${where.function ? ` in ${where.function}()` : ''}`,
            `Source confidence: ${where.location_confidence ?? 'legacy record'}`,
            ...(typeof where.source === 'string' && where.source ? [`${where.line} | ${where.source}`] : []),
        ] : ['Location unavailable'];
        const locals = Object.entries(record.locals ?? {}).map(([key, value]) => `${key} = ${value}`);
        const explanation = record.explanation;
        const steps: string[] = [];
        if (explanation && typeof explanation === 'object') {
            if ('meaning' in explanation && typeof explanation.meaning === 'string') {
                steps.push(explanation.meaning);
            }
            if ('evidence' in explanation && typeof explanation.evidence === 'string') {
                steps.push(explanation.evidence);
            }
            if ('suggestions' in explanation && Array.isArray(explanation.suggestions)) {
                steps.push(...explanation.suggestions.filter(step => typeof step === 'string').slice(0, 20));
            }
        }
        return [
            `${record.type}: ${record.message}`, `Time: ${record.time ?? 'unknown'}`,
            `Occurrences in index: ${count}`, `Fingerprint: ${entry.group}`,
            '\nLocation', ...location,
            ...(steps.length ? ['\nSuggested investigation', ...steps] : []),
            ...(locals.length ? ['\nLocals', ...locals] : []),
            '\nTraceback', this.traceback(entry),
        ].join('\n');
    }

    private traceback(entry: Entry) {
        const formatFrames = (frames: unknown) => Array.isArray(frames) ? frames.flatMap(frame => {
            if (!frame || typeof frame.file !== 'string' || !Number.isSafeInteger(frame.line)) {
                return [];
            }
            const name = typeof frame.function === 'string' ? ` in ${frame.function}()` : '';
            const source = typeof frame.source === 'string' && frame.source ? [`    ${frame.source.trim()}`] : [];
            return [`  ${frame.file}:${frame.line}${name}`, ...source];
        }) : [];
        const lines = formatFrames(entry.record.frames);
        if (Array.isArray(entry.record.exception_chain)) {
            for (const value of entry.record.exception_chain) {
                if (!value || typeof value !== 'object') {
                    continue;
                }
                const node = value as Record<string, unknown>;
                if (typeof node.relation !== 'string' || !Number.isSafeInteger(node.parent)) {
                    continue;
                }
                if (Number.isSafeInteger(node.reference)) {
                    lines.push(`  ${node.relation} of #${node.parent}: see #${node.reference}`);
                } else if (Number.isSafeInteger(node.id) && typeof node.type === 'string' &&
                           typeof node.message === 'string') {
                    lines.push(`#${node.id} ${node.relation} of #${node.parent}: ${node.type}: ${node.message}`);
                    lines.push(...formatFrames(node.frames));
                }
            }
        }
        if (entry.record.exception_chain_truncated === true) {
            lines.push('Additional exception-chain entries were omitted.');
        }
        return lines.join('\n') || '(No full stack was recorded.)';
    }

    private markdown(entry: Entry) {
        const body = this.report(entry);
        let longest = 2;
        for (const run of body.matchAll(/`+/g)) {
            longest = Math.max(longest, run[0].length);
        }
        const fence = '`'.repeat(longest + 1);
        return `## Python exception\n\n${fence}text\n${body}\n${fence}\n`;
    }

    private async copy(entry?: Entry) {
        const selected = entry && isEntry(entry) ? entry : this.latest ?? this.model.latest();
        if (!selected) {
            return;
        }
        const option = await vscode.window.showQuickPick(['Message', 'Traceback', 'File Path', 'JSON Record', 'Markdown Report']);
        const copies: Record<string, () => string> = {
            Message: () => selected.record.message,
            Traceback: () => this.traceback(selected),
            'File Path': () => selected.record.where?.file ?? '',
            'JSON Record': () => JSON.stringify(selected.record, null, 2),
            'Markdown Report': () => this.markdown(selected),
        };
        if (option) {
            await vscode.env.clipboard.writeText(copies[option]());
        }
    }

    private async export() {
        const destination = await vscode.window.showSaveDialog({ filters: { JSONL: ['jsonl'] },
            saveLabel: 'Export filtered errors' });
        if (destination) {
            const entries = this.model.groups(this.filter).flat();
            await vscode.workspace.fs.writeFile(destination, Buffer.from(
                entries.map(entry => JSON.stringify(entry.record) + '\n').join('')));
        }
    }

    dispose() {
        this.stopped = true;
        clearTimeout(this.timer);
        clearTimeout(this.highlight);
        clearInterval(this.poll);
        for (const item of [...this.watchers, ...this.disposables, this.changed, this.view,
            this.decoration, this.diagnostics, this.issues, this.details]) {
            item.dispose();
        }
    }
}

const onboarding = `beutilogs — Getting Started

1. Install the Python wheel from the beutilogs GitHub Releases page or install
   the project checkout with: python -m pip install .
2. Install the VSIX through Extensions > Install from VSIX.
3. Open and trust your Python project. Save the following as demo.py:

import beutilogs

beutilogs.install(path="beutilogs.jsonl")

def main():
    values = [1, 2, 3]
    print(values[99])

if __name__ == "__main__":
    main()

4. Run python demo.py from the workspace root.
5. Open the beutilogs Activity Bar view, expand the error, and select its location.

The extension reads JSONL from Python processes you configure with beutilogs.
Use beutilogs.logFiles for other workspace log paths and beutilogs.pathMappings
for source paths recorded inside containers.
`;

export async function activate(context: vscode.ExtensionContext) {
    const inspector = new Inspector();
    context.subscriptions.push(inspector);
    await inspector.refresh();
}
