import type { ReactNode } from 'react';

/** One accent colour per page. */
const accents = {
    cyan: ['text-cyan-700 dark:text-cyan-400', 'bg-cyan-500'],
    pink: ['text-pink-600 dark:text-pink-400', 'bg-pink-500'],
    blue: ['text-blue-600 dark:text-blue-400', 'bg-blue-500'],
    indigo: ['text-indigo-600 dark:text-indigo-400', 'bg-indigo-500'],
    violet: ['text-violet-600 dark:text-violet-400', 'bg-violet-500'],
    orange: ['text-orange-700 dark:text-orange-400', 'bg-orange-500'],
    emerald: ['text-emerald-700 dark:text-emerald-400', 'bg-emerald-500'],
    teal: ['text-teal-700 dark:text-teal-400', 'bg-teal-500'],
    amber: ['text-amber-700 dark:text-amber-400', 'bg-amber-500'],
} as const;

interface PageHeaderProps {
    title: string;
    accent: string;
    color: keyof typeof accents;
    subtitle: ReactNode;
    /** Keep the subtitle on phones, for pages where it is part of the content. */
    showSubtitle?: boolean;
    /** Small text after the title, phones only. */
    note?: ReactNode;
    /** Controls to the right of the title; below it on phones. */
    actions?: ReactNode;
    /** Page tabs under the title. */
    children?: ReactNode;
}

/** The title block every page shares. Put it in a `page-shell`. */
export default function PageHeader({ title, accent, color, subtitle, showSubtitle = false, note, actions, children }: PageHeaderProps) {
    const [text, bar] = accents[color];
    return (
        <header className="mb-4 sm:mb-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                    <h1 className="text-2xl font-bold leading-tight tracking-tight text-slate-900 sm:text-3xl md:text-4xl dark:text-slate-100">
                        {title} <span className={text}>{accent}</span>
                        {note && <span className="ml-2 text-sm font-semibold text-slate-500 sm:hidden dark:text-slate-400">{note}</span>}
                    </h1>
                    <div className={`mt-2 hidden h-1 w-32 rounded sm:block ${bar}`} />
                    <p className={`mt-3 max-w-4xl text-sm text-slate-600 md:text-base dark:text-slate-300 ${showSubtitle ? '' : 'hidden sm:block'}`}>{subtitle}</p>
                </div>
                {actions}
            </div>
            {children && <div className="mt-2 sm:mt-5">{children}</div>}
        </header>
    );
}
