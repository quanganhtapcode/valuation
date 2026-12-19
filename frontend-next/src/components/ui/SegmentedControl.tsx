'use client';

import type { ReactNode } from 'react';

export interface SegmentedOption<T extends string> {
    id: T;
    label: ReactNode;
    /** Optional longer description, shown as a native tooltip. */
    hint?: string;
    /** Accessible name; required when label is an icon only. */
    ariaLabel?: string;
}

interface SegmentedControlProps<T extends string> {
    options: readonly SegmentedOption<T>[];
    value: T;
    onChange: (value: T) => void;
    ariaLabel: string;
    className?: string;
}

/**
 * Site-wide second-level selector: one grey track with the active option raised.
 * Use underline tabs for page sections and keep rounded-full for badges only.
 */
export default function SegmentedControl<T extends string>({ options, value, onChange, ariaLabel, className = '' }: SegmentedControlProps<T>) {
    return (
        <div className={`max-w-full overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${className}`}>
            <div role="group" aria-label={ariaLabel} className="inline-flex gap-0.5 rounded-lg bg-slate-100 p-1 dark:bg-slate-800/80">
                {options.map((option) => {
                    const active = option.id === value;
                    return (
                        <button
                            key={option.id}
                            type="button"
                            aria-pressed={active}
                            title={option.hint ?? option.ariaLabel}
                            aria-label={option.ariaLabel}
                            onClick={() => onChange(option.id)}
                            className={`inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
                                active
                                    ? 'bg-white font-semibold text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white'
                                    : 'text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
                            }`}
                        >
                            {option.label}
                        </button>
                    );
                })}
            </div>
        </div>
    );
}
