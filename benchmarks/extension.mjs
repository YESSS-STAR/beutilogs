// Run after compiling the extension: node --expose-gc benchmarks/extension.mjs
import { appendFile, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { performance } from 'node:perf_hooks';
import { Model } from '../vscode-extension/dist/src/model.js';
import { Tail } from '../vscode-extension/dist/src/records.js';

const directory = await mkdtemp(join(tmpdir(), 'beutilogs-benchmark-'));
const file = join(directory, 'benchmark.jsonl');
const events = Array.from({ length: 50000 }, (_, id) => JSON.stringify({
    event_id: String(id), type: id % 2 ? 'IndexError' : 'KeyError',
    message: `Missing example ${id % 100}`, where: { file: 'app.py', line: id % 50 + 1 },
    time: '2026-12-19T00:00:00Z',
})).join('\n') + '\n';
const samples = { index: [], append: [], search: [], unchangedPoll: [], heap: [] };
console.log(process.platform, process.arch, process.version, `${Buffer.byteLength(events)} initial input bytes`);
try {
    for (let iteration = 0; iteration < 7; iteration++) {
        await writeFile(file, events);
        global.gc?.();
        const heap = process.memoryUsage().heapUsed;
        const model = new Model();
        const tail = new Tail();
        const read = () => tail.read(file, () => model.clear(), (record, live) => {
            model.add(record, file, directory, live, 2000);
        });
        let start = performance.now();
        await read();
        samples.index.push(performance.now() - start);
        global.gc?.();
        samples.heap.push((process.memoryUsage().heapUsed - heap) / 1024 / 1024);
        await appendFile(file, JSON.stringify({
            event_id: `new-${iteration}`, type: 'ValueError', message: 'new event',
        }) + '\n');
        start = performance.now();
        await read();
        samples.append.push(performance.now() - start);
        start = performance.now();
        for (let run = 0; run < 40; run++) {
            model.groups('type:keyerror message:missing');
        }
        samples.search.push((performance.now() - start) / 40);
        start = performance.now();
        await read();
        samples.unchangedPoll.push(performance.now() - start);
    }
    for (const [name, values] of Object.entries(samples)) {
        const median = values.sort((a, b) => a - b)[Math.floor(values.length / 2)];
        console.log(`${name}: ${median.toFixed(3)} ${name === 'heap' ? 'MiB' : 'ms'}`);
    }
} finally {
    await rm(directory, { recursive: true, force: true });
}
