'use client';

import { errorText, fileSize, MasterError, save, type FileJob } from './api';
import { fill, type Copy } from './copy';
import { card, faint, secondary } from './styles';

export const isActive = (job: FileJob) => job.state === 'waiting' || job.state === 'building';

function describe(job: FileJob, copy: Copy, locale: string): string {
    const count = (job.rows ?? 0).toLocaleString(locale);
    if (job.state === 'waiting') return copy.waiting;
    if (job.state === 'building') return job.total ? fill(copy.buildingPart, { done: job.done ?? 0, total: job.total })
        : job.rows ? fill(copy.building, { count }) : copy.preparing;
    if (job.state === 'failed') return errorText(new MasterError(job.error ?? 'OTHER', job.message), copy);
    return [
        job.rows === undefined ? fileSize(job.size ?? 0, locale) : fill(copy.ready, { count, size: fileSize(job.size ?? 0, locale) }),
        (job.sheets ?? 1) > 1 ? fill(copy.sheets, { count: job.sheets ?? 1 }) : '',
        job.cut ? fill(copy.cut, { count: job.cut.toLocaleString(locale) }) : '',
    ].filter(Boolean).join(' · ');
}

export default function Files({ files, copy, locale, onCancel, onRemove }: {
    files: FileJob[]; copy: Copy; locale: string; onCancel: (id: string) => void; onRemove: (id: string) => void;
}) {
    if (!files.length) return null;
    return <section className={`${card} mb-4`}>
        <h2 className="text-base font-semibold">{copy.files}</h2>
        <p className={faint}>{copy.filesNote}</p>
        <ul className="mt-2 max-h-64 divide-y divide-slate-200 overflow-y-auto dark:divide-slate-800">
            {files.map(job => <li key={job.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <div className="min-w-0">
                    <p className="break-all text-sm font-medium">{job.name}</p>
                    <p className={`break-words ${faint}`} aria-live="polite">{describe(job, copy, locale)}</p>
                </div>
                <div className="flex gap-2">
                    {job.state === 'ready' && <button type="button" className={secondary} onClick={() => save(job)}>{copy.download}</button>}
                    {isActive(job)
                        ? <button type="button" className={secondary} onClick={() => onCancel(job.id)}>{copy.cancel}</button>
                        : <button type="button" className={secondary} onClick={() => onRemove(job.id)}>{copy.remove}</button>}
                </div>
            </li>)}
        </ul>
    </section>;
}
