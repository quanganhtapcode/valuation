'use client';

import { useEffect, useRef } from 'react';
import { localizedCopy } from '@/lib/i18n/copy';
import type { Lang } from '@/lib/i18n/translations';

const SEEN_KEY = 'downloads-usage-seen';

/** Data-sharing note: always on the page, and as a popup on the first visit. */
export default function UsageNotice({ lang }: { lang: Lang }) {
    const copy = localizedCopy[lang].components_Downloads_UsageNotice;
    const dialogRef = useRef<HTMLDialogElement>(null);

    useEffect(() => {
        try {
            if (localStorage.getItem(SEEN_KEY)) return;
        } catch {
            return; // Without storage the popup would return on every visit.
        }
        dialogRef.current?.showModal();
    }, []);

    const markSeen = () => {
        try { localStorage.setItem(SEEN_KEY, '1'); } catch { /* The note stays on the page. */ }
    };

    return <>
        <p className="rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-900 dark:bg-teal-950/30 dark:text-teal-100">{copy.note}</p>
        <dialog ref={dialogRef} onClose={markSeen} aria-labelledby="usage-title" aria-describedby="usage-note"
            onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}
            className="!m-auto w-[calc(100%-2rem)] max-w-md rounded-xl border border-slate-200 bg-white text-slate-900 shadow-xl backdrop:bg-slate-950/50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100">
            <div className="p-6">
                <h2 id="usage-title" className="text-lg font-bold">{copy.title}</h2>
                <p id="usage-note" className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{copy.note}</p>
                <button type="button" onClick={() => dialogRef.current?.close()}
                    className="mt-5 w-full rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800">{copy.ok}</button>
            </div>
        </dialog>
    </>;
}
