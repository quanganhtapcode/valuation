'use client';

import { useState, type ReactNode } from 'react';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';

const FIRST_ROWS = 15;

type Props<T> = { peers: T[]; children: (rows: T[]) => ReactNode };

/** Tiny earnings give meaningless multiples in the millions; cap them so one row cannot stretch the table. */
export function times(value: number, digits: number): string {
    if (Math.abs(value) >= 1000) return value > 0 ? '>999×' : '<-999×';
    return `${value.toFixed(Math.abs(value) >= 100 ? 0 : digits)}×`;
}

/** Slides sideways only, without bouncing, so a vertical swipe always moves the page. Long industries start folded. */
export default function PeerFrame<T extends { isCurrent?: boolean }>({ peers, children }: Props<T>) {
    const { lang } = useLanguage();
    const t = translations[lang].detail;
    const [open, setOpen] = useState(false);
    // The stock being viewed stays listed even when it ranks below the fold.
    const top = peers.filter((peer, i) => i < FIRST_ROWS || peer.isCurrent);
    const hidden = peers.length - top.length;

    return (
        <>
            <div className="overflow-x-auto overflow-y-hidden overscroll-x-none">{children(open ? peers : top)}</div>
            {hidden > 0 && (
                <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
                    className="h-11 w-full border-t border-slate-200 text-sm font-medium text-slate-700 transition hover:bg-slate-50 hover:text-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 dark:hover:text-blue-300">
                    {open ? t.showLess : `${t.showMore} (${hidden})`}
                </button>
            )}
        </>
    );
}
