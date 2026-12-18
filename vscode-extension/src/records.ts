import { createHash } from 'node:crypto';
import { open } from 'node:fs/promises';

export interface Location {
    file: string;
    line: number;
    function?: string;
    source?: string;
    location_confidence?: string;
}

export interface ErrorRecord {
    type: string;
    message: string;
    time?: string;
    severity?: string;
    event_id?: string;
    fingerprint?: string;
    where?: Location | null;
    locals?: Record<string, unknown>;
    frames?: unknown[];
    exception_chain?: unknown[];
    exception_chain_truncated?: boolean;
    explanation?: unknown;
}

export interface Entry {
    record: ErrorRecord;
    id: string;
    group: string;
    root: string;
    live: boolean;
    timestamp: number;
}

const maxLine = 256 * 1024;
const chunkSize = 64 * 1024;
const initialBytes = 8 * 1024 * 1024;
const sensitive = /password|passwd|secret|token|api[_-]?key|authorization|credential|private[_-]?key|cookie/i;

export function parse(line: Buffer): ErrorRecord | undefined {
    try {
        const value: ErrorRecord = JSON.parse(line.toString('utf8'));
        if (!value || typeof value.type !== 'string' || !value.type || typeof value.message !== 'string') {
            return;
        }
        if (!value.where || typeof value.where.file !== 'string' ||
            !Number.isSafeInteger(value.where.line) || value.where.line < 1) {
            value.where = null;
        } else {
            for (const key of ['function', 'source', 'location_confidence'] as const) {
                if (typeof value.where[key] !== 'string') {
                    delete value.where[key];
                }
            }
        }
        for (const key of ['time', 'severity', 'event_id', 'fingerprint'] as const) {
            if (typeof value[key] !== 'string') {
                delete value[key];
            }
        }
        if (value.locals && typeof value.locals === 'object' && !Array.isArray(value.locals)) {
            value.locals = Object.fromEntries(Object.entries(value.locals).slice(0, 100)
                .map(([key, entry]) => [key, sensitive.test(key) ? '<redacted>' :
                    typeof entry === 'string' ? entry : '<unavailable>']));
        } else {
            delete value.locals;
        }
        return value;
    } catch {
        return;
    }
}

export function fingerprint(record: ErrorRecord): string {
    return record.fingerprint || createHash('sha256').update(JSON.stringify([
        record.type, record.where?.file, record.where?.line, record.where?.function,
        record.message.replace(/\b0x[\da-f]+\b/gi, '<address>'),
    ])).digest('hex');
}

export function matches(entry: Entry, filter: string, count: number): boolean {
    const record = entry.record;
    const fields: Record<string, string> = {
        type: record.type, file: record.where?.file ?? '', function: record.where?.function ?? '',
        severity: record.severity ?? 'error', time: record.time ?? '', fingerprint: entry.group,
        message: record.message,
    };
    const all = Object.values(fields).join(' ').toLowerCase();
    return (filter.match(/[^\s"]+:"[^"]*"|"[^"]*"|[^\s"]+/g) ?? []).every(term => {
        const split = term.indexOf(':');
        const key = term.slice(0, split).toLowerCase();
        const query = term.slice(split + 1).replace(/^"|"$/g, '').toLowerCase();
        if (split > 0 && key === 'count') {
            return Number.isInteger(Number(query)) && count >= Number(query);
        }
        if (split > 0 && Object.hasOwn(fields, key)) {
            return fields[key].toLowerCase().includes(query);
        }
        return all.includes(term.replace(/^"|"$/g, '').toLowerCase());
    });
}

export class Tail {
    private offset = 0;
    private partial = Buffer.alloc(0);
    private boundary = Buffer.alloc(0);
    private identity?: string;
    private dropping = false;

    async read(file: string, reset: () => void, receive: (record: ErrorRecord, live: boolean) => void) {
        const handle = await open(file, 'r');
        try {
            const stat = await handle.stat();
            if (!stat.isFile()) {
                return;
            }
            const identity = `${stat.dev}:${stat.ino}:${stat.birthtimeMs}`;
            const sample = Buffer.alloc(this.boundary.length);
            if (sample.length && stat.size >= this.offset) {
                await handle.read(sample, 0, sample.length, this.offset - sample.length);
            }
            const same = this.identity === identity && stat.size >= this.offset && sample.equals(this.boundary);
            if (!same) {
                if (this.identity !== undefined) {
                    reset();
                }
                this.offset = Math.max(0, stat.size - initialBytes);
                this.partial = Buffer.alloc(0);
                this.boundary = Buffer.alloc(0);
                this.dropping = this.offset > 0;
                this.identity = identity;
            }
            const buffer = Buffer.alloc(chunkSize);
            while (this.offset < stat.size) {
                const { bytesRead } = await handle.read(buffer, 0, Math.min(chunkSize, stat.size - this.offset), this.offset);
                if (!bytesRead) {
                    break;
                }
                this.offset += bytesRead;
                this.boundary = Buffer.concat([this.boundary, buffer.subarray(0, bytesRead)]).subarray(-32);
                let start = 0;
                while (start < bytesRead) {
                    const newline = buffer.subarray(0, bytesRead).indexOf(10, start);
                    const end = newline === -1 ? bytesRead : newline;
                    if (!this.dropping && this.partial.length + end - start <= maxLine) {
                        this.partial = Buffer.concat([this.partial, buffer.subarray(start, end)]);
                    } else {
                        this.dropping = true;
                    }
                    if (newline === -1) {
                        break;
                    }
                    if (!this.dropping) {
                        const record = parse(this.partial);
                        if (record) {
                            receive(record, same);
                        }
                    }
                    this.partial = Buffer.alloc(0);
                    this.dropping = false;
                    start = end + 1;
                }
            }
        } finally {
            await handle.close();
        }
    }
}
