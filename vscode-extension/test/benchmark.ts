import { mkdtemp, writeFile, appendFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import * as path from 'node:path';
import { performance } from 'node:perf_hooks';
import { Tail } from '../src/records';
import { Model } from '../src/model';

async function main() {
    const root = await mkdtemp(path.join(tmpdir(), 'beutilogs-benchmark-'));
    try {
        const file = path.join(root, 'errors.jsonl');
        const lines = Array.from({ length: 50000 }, (_, index) => JSON.stringify({
            type: 'KeyError', message: 'missing user profile',
            event_id: String(index), where: { file: 'app.py', line: 1 + index % 250 },
        }));
        const input = lines.join('\n') + '\n';
        await writeFile(file, input);
        const model = new Model();
        const tail = new Tail();
        const read = () => tail.read(file, () => model.removeFile(file),
            (record, live) => model.add(record, file, root, live, 2000));
        const start = performance.now();
        await read();
        const indexed = performance.now();
        await appendFile(file, lines.slice(0, 100).join('\n') + '\n');
        const appended = performance.now();
        await read();
        const updated = performance.now();
        for (let index = 0; index < 50; index++) {
            model.groups('type:keyerror message:"user profile" count:2');
        }
        console.log(JSON.stringify({
            node: process.version, platform: process.platform, bytes: Buffer.byteLength(input),
            records: model.size, initialMs: indexed - start, incrementalMs: updated - appended,
            searchMs: (performance.now() - updated) / 50, rssBytes: process.memoryUsage().rss,
        }));
    } finally {
        await rm(root, { recursive: true, force: true });
    }
}

void main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
