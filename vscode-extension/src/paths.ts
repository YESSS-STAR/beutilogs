import { realpath, stat } from 'node:fs/promises';
import * as path from 'node:path';

export function within(root: string, file: string) {
    const relative = path.relative(root, file);
    return relative !== '..' && !relative.startsWith('..' + path.sep) && !path.isAbsolute(relative);
}

export async function resolveSource(root: string, reported: string, mapping: Record<string, string>) {
    if (!reported || reported.startsWith('<') || /[\x00-\x1f\x7f]/.test(reported)) {
        return;
    }
    const normalized = reported.replace(/\\/g, '/');
    const prefixes = Object.keys(mapping).sort((a, b) => b.length - a.length);
    let candidate = reported;
    for (const prefix of prefixes) {
        const from = prefix.replace(/\\/g, '/').replace(/\/+$/, '');
        if (from && (normalized === from || normalized.startsWith(from + '/'))) {
            if (typeof mapping[prefix] !== 'string') {
                return;
            }
            candidate = path.resolve(root, mapping[prefix], normalized.slice(from.length).replace(/^\/+/, ''));
            break;
        }
    }
    if (candidate === reported && path.win32.isAbsolute(normalized) && !path.isAbsolute(normalized)) {
        return;
    }
    try {
        const absolute = path.resolve(root, candidate.replace(/\\/g, '/'));
        if (!within(root, absolute)) {
            return;
        }
        const canonical = await realpath(absolute);
        const canonicalRoot = await realpath(root);
        if (within(canonicalRoot, canonical) && (await stat(canonical)).isFile()) {
            return canonical;
        }
    } catch {
        return;
    }
}
