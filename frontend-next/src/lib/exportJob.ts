import { apiFetch } from '@/lib/api/fetch';
import { apiUrl, resolveApiLink } from '@/lib/api/core';

export type ExportProgress = { state: 'waiting' | 'building'; done: number; total: number };
type ExportJob = { state: string; done?: number; total?: number; url?: string; rows?: string };

export class ExportError extends Error {
    constructor(readonly status: number) {
        super(`Export failed (${status})`);
    }
}

const pause = (ms: number, signal: AbortSignal) => new Promise<void>((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener('abort', () => { clearTimeout(timer); reject(signal.reason); }, { once: true });
});

/**
 * Ask the server to prepare a file, follow its progress, then let the browser download it.
 * Repeating the same request joins the file already being prepared.
 */
export async function downloadExport(
    kind: 'financials' | 'market' | 'archive',
    query: URLSearchParams | string,
    signal: AbortSignal,
    onProgress?: (progress: ExportProgress) => void,
): Promise<{ rows: number }> {
    const url = apiUrl(`/exports/jobs?kind=${kind}&${query}`);
    let failures = 0;
    for (let attempt = 0; ; attempt++) {
        let job: ExportJob | null = null;
        try {
            const response = await apiFetch(url, { signal, cache: 'no-store' });
            if (!response.ok) throw new ExportError(response.status);
            job = await response.json() as ExportJob;
            failures = 0;
        } catch (error) {
            // A dropped connection or a server restart should not lose a long export.
            const passing = !(error instanceof ExportError) || error.status === 502 || error.status === 504;
            if (signal.aborted || !passing || ++failures > 5) throw error;
        }
        if (job?.state === 'ready' && job.url) {
            const link = document.createElement('a');
            link.href = resolveApiLink(job.url);
            document.body.appendChild(link);
            link.click();
            link.remove();
            return { rows: Number(job.rows) || 0 };
        }
        if (job) onProgress?.({ state: job.state === 'building' ? 'building' : 'waiting', done: job.done ?? 0, total: job.total ?? 0 });
        await pause(Math.min(1000 + attempt * 500, 5000), signal);
    }
}
