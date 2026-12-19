'use client';

import { useI18n } from '@/contexts/LanguageContext';

export default function FundsTabs({ value, onChange }: { value: 'nav' | 'compare'; onChange: (value: 'nav' | 'compare') => void }) {
    const { messages: { fundTabs } } = useI18n();
    return <div role="tablist" aria-label={fundTabs.label} className="flex overflow-x-auto border-b sm:mt-5 border-slate-200 dark:border-slate-800" onKeyDown={event => {
        if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) {
            event.preventDefault();
            const next = event.key === 'Home' ? 'nav' : event.key === 'End' ? 'compare' : value === 'nav' ? 'compare' : 'nav';
            onChange(next);
            event.currentTarget.querySelector<HTMLButtonElement>(`#fund-tab-${next}`)?.focus();
        }
    }}>{(['nav', 'compare'] as const).map(tab => <button type="button" key={tab} id={`fund-tab-${tab}`} role="tab" aria-selected={value === tab} aria-controls={`fund-panel-${tab}`} tabIndex={value === tab ? 0 : -1} onClick={() => onChange(tab)} className={`shrink-0 border-b-2 px-4 py-2.5 text-sm font-semibold transition-colors sm:px-5 sm:py-3 sm:text-base outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 ${value === tab ? 'border-blue-600 text-blue-700 dark:text-blue-400' : 'border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'}`}>{tab === 'nav' ? 'NAV' : fundTabs.compare}</button>)}</div>;
}
