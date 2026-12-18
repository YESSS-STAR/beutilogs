import { createHash } from 'node:crypto';
import { ErrorRecord, Entry, fingerprint, matches } from './records';

const maximumBytes = 32 * 1024 * 1024;

export class Model {
    private entries = new Map<string, { entry: Entry; file: string; size: number }>();
    private bytes = 0;

    add(record: ErrorRecord, file: string, root: string, live: boolean, maximum: number) {
        let json: string;
        try {
            json = JSON.stringify(record);
        } catch {
            return false;
        }
        const id = record.event_id || createHash('sha256').update(json).digest('hex');
        if (this.entries.has(id)) {
            return false;
        }
        const size = Buffer.byteLength(json);
        const time = Date.parse(record.time ?? '');
        const timestamp = Number.isFinite(time) ? time : -Infinity;
        this.entries.set(id, { entry: { id, group: fingerprint(record), record, root, live, timestamp }, file, size });
        this.bytes += size;
        while (this.entries.size > maximum || this.bytes > maximumBytes) {
            const key = this.entries.keys().next().value;
            if (key === undefined) {
                break;
            }
            this.remove(key);
        }
        return true;
    }

    remove(id: string) {
        const item = this.entries.get(id);
        if (item) {
            this.bytes -= item.size;
            this.entries.delete(id);
        }
    }

    removeFile(file: string) {
        for (const [id, item] of this.entries) {
            if (item.file === file) {
                this.remove(id);
            }
        }
    }

    clear() {
        this.entries.clear();
        this.bytes = 0;
    }

    get size() {
        return this.entries.size;
    }

    all() {
        return [...this.entries.values()].map(item => item.entry);
    }

    latest() {
        let latest: Entry | undefined;
        for (const { entry } of this.entries.values()) {
            if (!latest || entry.timestamp >= latest.timestamp) {
                latest = entry;
            }
        }
        return latest;
    }

    groups(filter: string) {
        const groups = new Map<string, Entry[]>();
        const newestFirst = this.all().reverse().sort((a, b) => b.timestamp - a.timestamp);
        for (const entry of newestFirst) {
            const group = groups.get(entry.group) ?? [];
            group.push(entry);
            groups.set(entry.group, group);
        }
        return [...groups.values()].map(group =>
            group.filter(entry => matches(entry, filter, group.length))).filter(group => group.length);
    }
}
