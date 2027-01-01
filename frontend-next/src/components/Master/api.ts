import { fill, type Copy } from './copy';

export type Source = { id: string; size: number; updated: number };
export type Column = { name: string; type: string; key: boolean };
export type Table = { name: string; view: boolean; columns: Column[] };
export type Value = string | number | null;
export type Page = { columns: string[]; rows: Value[][]; more: boolean; seconds: number };
export type Filter = { column: string; operator: keyof Copy['operators']; value: string };
export type Format = 'csv' | 'xlsx' | 'dta';
/** What is wanted: a table with filters, the owner's own SQL, or a ready-made dataset. */
export type Query = { db: string; sql: string } | { export: 'market' | 'financials'; params: Record<string, string> } | {
    db: string; table: string; filters: Filter[]; columns: string[]; sort?: string; descending?: boolean;
};
export type FileJob = {
    id: string; name: string; state: 'waiting' | 'building' | 'ready' | 'failed'; db: string;
    rows?: number; done?: number; total?: number; size?: number; sheets?: number; cut?: number; error?: string; message?: string;
};

export class MasterError extends Error {
    constructor(readonly code: string, message = '', readonly seconds = 0) {
        super(message);
    }
}

export function errorText(error: unknown, copy: Copy): string {
    const { code, message, seconds } = error instanceof MasterError ? error : new MasterError('OFFLINE');
    const text = (copy.errors as Record<string, string>)[code] ?? copy.errors.OTHER;
    return fill(text, { message, minutes: Math.ceil(seconds / 60) });
}

/** Ask the private API; a body makes it a POST. */
export async function ask<T>(path: string, csrf = '', body?: object): Promise<T> {
    const response = await fetch(`/api/master/${path}`, body === undefined ? { cache: 'no-store' } : {
        method: 'POST', cache: 'no-store', body: JSON.stringify(body),
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    });
    const answer = await response.json().catch(() => null);
    if (!response.ok || answer === null) {
        throw new MasterError(answer?.error?.code ?? 'OFFLINE', answer?.error?.message, answer?.error?.seconds);
    }
    return answer as T;
}

/** 32 hex digits, so that a running query can be cancelled by name. */
export function newId(): string {
    return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');
}

export function fileSize(bytes: number, locale: string): string {
    const [value, unit] = bytes >= 1e9 ? [bytes / 1e9, 'GB'] : bytes >= 1e6 ? [bytes / 1e6, 'MB'] : [bytes / 1e3, 'KB'];
    return `${value.toLocaleString(locale, { maximumFractionDigits: value < 10 ? 1 : 0 })} ${unit}`;
}

/** Start a browser download of a finished file. */
export function save(job: FileJob) {
    const link = document.createElement('a');
    link.href = `/api/master/files/${job.id}/download`;
    link.download = job.name;
    document.body.appendChild(link);
    link.click();
    link.remove();
}
