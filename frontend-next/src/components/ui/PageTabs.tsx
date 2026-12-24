'use client';

import type { ReactNode } from 'react';

const colors = {
    cyan: ['border-cyan-600 text-cyan-700 dark:text-cyan-400', 'focus-visible:ring-cyan-500'],
    blue: ['border-blue-600 text-blue-700 dark:text-blue-400', 'focus-visible:ring-blue-500'],
    violet: ['border-violet-600 text-violet-700 dark:text-violet-400', 'focus-visible:ring-violet-500'],
    teal: ['border-teal-600 text-teal-700 dark:text-teal-400', 'focus-visible:ring-teal-500'],
} as const;

interface PageTabsProps<T extends string> {
    /** Tab `x` gets the id `{name}-tab-x` and controls `{name}-panel-x`. */
    name: string;
    tabs: readonly { id: T; label: ReactNode }[];
    value: T;
    onChange: (value: T) => void;
    ariaLabel: string;
    color: keyof typeof colors;
}

/** Underline tabs that switch the main section of a page; use SegmentedControl for filters. */
export default function PageTabs<T extends string>({ name, tabs, value, onChange, ariaLabel, color }: PageTabsProps<T>) {
    const [selected, ring] = colors[color];
    return (
        <div role="tablist" aria-label={ariaLabel} className="flex overflow-x-auto border-b border-slate-200 dark:border-slate-800"
            onKeyDown={event => {
                const index = tabs.findIndex(tab => tab.id === value);
                const next = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: tabs.length - 1 }[event.key];
                if (next === undefined) return;
                event.preventDefault();
                const { id } = tabs[(next + tabs.length) % tabs.length];
                onChange(id);
                event.currentTarget.querySelector<HTMLButtonElement>(`#${name}-tab-${id}`)?.focus();
            }}>
            {tabs.map(tab => (
                <button key={tab.id} type="button" role="tab" id={`${name}-tab-${tab.id}`} aria-selected={value === tab.id}
                    aria-controls={`${name}-panel-${tab.id}`} tabIndex={value === tab.id ? 0 : -1} onClick={() => onChange(tab.id)}
                    className={`shrink-0 whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-semibold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-inset sm:px-5 sm:py-3 sm:text-base ${ring} ${value === tab.id
                        ? selected
                        : 'border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'}`}>
                    {tab.label}
                </button>
            ))}
        </div>
    );
}
