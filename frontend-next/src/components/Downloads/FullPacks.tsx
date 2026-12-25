'use client';

import { useEffect, useRef, useState } from 'react';
import { TableTitle } from '@/components/ui/DataTable';
import { apiFetch } from '@/lib/api/fetch';
import { apiUrl } from '@/lib/api/core';
import { downloadExport, type ExportProgress } from '@/lib/exportJob';
import { translations } from '@/lib/i18n/translations';

type Pack = { id: 'excel' | 'csv'; query: string; ready: boolean; size?: number; updated?: number };

/** One-click downloads of the whole market, usually prepared ahead of time. */
export default function FullPacks({ lang }: { lang: 'vi' | 'en' }) {
    const c = translations[lang].downloads.packs;
    const locale = translations[lang].overview.locale;
    const [packs, setPacks] = useState<Pack[]>([]);
    const [busy, setBusy] = useState<Pack['id'] | null>(null);
    const [progress, setProgress] = useState<ExportProgress | null>(null);
    const [failed, setFailed] = useState(false);
    const request = useRef<AbortController | null>(null);

    useEffect(() => {
        const controller = new AbortController();
        apiFetch(apiUrl(`/exports/packs?label_lang=${lang}`), { signal: controller.signal, cache: 'no-store' })
            .then(async response => { if (response.ok) setPacks(await response.json() as Pack[]); })
            .catch(() => { /* The form below still works. */ });
        return () => controller.abort();
    }, [lang]);
    useEffect(() => () => request.current?.abort(), []);

    const download = async (pack: Pack) => {
        const controller = new AbortController();
        request.current = controller;
        setBusy(pack.id);
        setFailed(false);
        setProgress(null);
        try {
            await downloadExport('financials', pack.query, controller.signal, setProgress);
        } catch {
            if (!controller.signal.aborted) setFailed(true);
        } finally {
            if (!controller.signal.aborted) setBusy(null);
        }
    };

    if (!packs.length) return null;
    return (
        <section className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:p-5">
            <TableTitle as="h2">{c.title}</TableTitle>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {packs.map(pack => (
                    <div key={pack.id} className="flex flex-col rounded-xl border border-slate-200 p-4 dark:border-slate-700">
                        <b className="text-sm">{c[pack.id][0]}</b>
                        <p className="mt-1 flex-1 text-sm text-slate-500">{c[pack.id][1]}</p>
                        <p className="mt-2 text-xs text-slate-500">
                            {pack.ready && pack.size && pack.updated
                                ? `${Math.max(1, Math.round(pack.size / 1e6)).toLocaleString(locale)} MB · ${c.updated} ${new Date(pack.updated * 1000).toLocaleDateString(locale)}`
                                : c.notReady}
                        </p>
                        <button type="button" onClick={() => download(pack)} disabled={busy !== null}
                            className="mt-3 w-full rounded-lg border border-teal-500 px-3 py-2.5 text-sm font-semibold text-teal-700 disabled:opacity-50 dark:text-teal-300">
                            {busy === pack.id ? <ExportStatus lang={lang} progress={progress} /> : c.download}
                        </button>
                    </div>
                ))}
            </div>
            {failed && <p role="alert" className="mt-3 text-sm text-rose-600">{translations[lang].downloads.errorFile}</p>}
        </section>
    );
}

export function ExportStatus({ lang, progress }: { lang: 'vi' | 'en'; progress: ExportProgress | null }) {
    const c = translations[lang].downloads;
    if (progress?.state === 'waiting') return c.packs.waiting;
    return progress?.total ? `${c.creating} ${Math.floor(progress.done / progress.total * 100)}%` : c.creating;
}
