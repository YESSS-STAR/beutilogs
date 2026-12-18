import assert from 'node:assert/strict';
import { appendFile, mkdir, mkdtemp, realpath, rename, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import * as path from 'node:path';
import { test } from 'node:test';
import { Model } from '../src/model';
import { ErrorRecord, parse, Tail } from '../src/records';
import { resolveSource } from '../src/paths';

const basic = { type: 'KeyError', message: 'Missing user', where: { file: 'app.py', line: 2 } };

test('legacy parsing, invalid records, and sensitive locals', () => {
    assert.deepEqual(parse(Buffer.from(JSON.stringify(basic))), basic);
    assert.equal(parse(Buffer.from('malformed')), undefined);
    assert.equal(parse(Buffer.from('null')), undefined);
    assert.equal(parse(Buffer.from('{"type":1,"message":"invalid"}')), undefined);
    const record = parse(Buffer.from(JSON.stringify({ ...basic, locals: { apiKey: 'hidden', name: "'Alex'" } })));
    assert.deepEqual(record?.locals, { apiKey: '<redacted>', name: "'Alex'" });
});

test('tail handles partial UTF-8, truncation, rotation, and oversize records', async () => {
    const root = await mkdtemp(path.join(tmpdir(), 'beutilogs-tail-'));
    try {
        const file = path.join(root, 'test.jsonl');
        const tail = new Tail();
        const values: [ErrorRecord, boolean][] = [];
        let resets = 0;
        const read = () => tail.read(file, () => { resets++; }, (record, live) => values.push([record, live]));
        const buffer = Buffer.from(JSON.stringify({ ...basic, message: 'é' }) + '\n');
        const split = buffer.indexOf(0xc3) + 1;
        await writeFile(file, buffer.subarray(0, split));
        await read();
        assert.equal(values.length, 0);
        await appendFile(file, buffer.subarray(split));
        await read();
        assert.equal(values[0][0].message, 'é');
        assert.equal(values[0][1], true);
        await writeFile(file, '{}\n');
        await read();
        assert.equal(resets, 1);
        await rename(file, file + '.1');
        await writeFile(file, 'x'.repeat(9 * 1024 * 1024) + '\n' + buffer.toString());
        await read();
        assert.equal(resets, 2);
        assert.equal(Number(values.length), 2);
        assert.equal(values[1][1], false);
    } finally {
        await rm(root, { recursive: true, force: true });
    }
});

test('workspace mappings and traversal rejection', async () => {
    const root = await mkdtemp(path.join(tmpdir(), 'beutilogs-path-'));
    try {
        const project = path.join(root, 'project');
        await mkdir(project);
        const file = path.join(project, 'app.py');
        await writeFile(file, 'pass');
        await writeFile(path.join(root, 'private.py'), 'private');
        assert.equal(await resolveSource(project, 'app.py', {}), await resolveSource(project, file, {}));
        assert.ok(await resolveSource(project, '/container/app.py', { '/container': '.' }));
        assert.ok(await resolveSource(project, 'C:\\remote\\app.py', { 'C:\\remote': '.' }));
        assert.equal(await resolveSource(project, '../private.py', {}), undefined);
        if (process.platform !== 'win32') {
            await symlink(path.join(root, 'private.py'), path.join(project, 'outside.py'));
            assert.equal(await resolveSource(project, 'outside.py', {}), undefined);
            const alias = path.join(root, 'alias');
            await symlink(project, alias, 'dir');
            assert.equal(await resolveSource(alias, file, {}), await realpath(file));
            assert.equal(await resolveSource(project, path.join(alias, 'app.py'), {}), await realpath(file));
        }
    } finally {
        await rm(root, { recursive: true, force: true });
    }
});

test('model deduplicates, groups, filters, and evicts old events', () => {
    const model = new Model();
    const add = (id: string, message = 'Missing user') =>
        model.add({ ...basic, event_id: id, message }, 'file', '.', true, 3);
    assert.equal(add('a'), true);
    assert.equal(add('a'), false);
    add('b');
    add('c', 'Missing role');
    assert.deepEqual(model.groups('type:keyerror message:"missing user" count:2').map(group => group.length), [2]);
    add('d');
    assert.equal(model.all().some(entry => entry.id === 'a'), false);
    assert.equal(model.groups('severity:error file:app.py').length, 2);
    model.removeFile('file');
    assert.equal(model.size, 0);
});

test('latest entry and group ordering use recorded time across files', () => {
    const model = new Model();
    model.add({ ...basic, event_id: 'new', time: '2026-12-19T01:00:00Z' }, 'first', '.', false, 100);
    model.add({ ...basic, event_id: 'old', time: '2026-12-19T00:00:00Z' }, 'second', '.', false, 100);
    assert.equal(model.latest()?.id, 'new');
    assert.deepEqual(model.groups('')[0].map(entry => entry.id), ['new', 'old']);
});
