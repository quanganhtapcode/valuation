'use client';

import { useEffect, useState, useRef } from 'react';
import { type DisplayUnit } from './types';

// ── Settings Popover ──────────────────────────────────────────────────────────

export function SettingsPopover({
    displayUnit,
    setDisplayUnit,
    units,
    title,
}: {
    displayUnit: DisplayUnit;
    setDisplayUnit: (u: DisplayUnit) => void;
    units: { id: DisplayUnit; label: string; divisor: number }[];
    title: string;
}) {
    const [open, setOpen] = useState(false);
    const ref = useRef<HTMLDivElement>(null);

    useEffect(() => {
        function onClickOutside(e: MouseEvent) {
            if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
        }
        if (open) document.addEventListener('mousedown', onClickOutside);
        return () => document.removeEventListener('mousedown', onClickOutside);
    }, [open]);

    return (
        <div ref={ref} className="relative">
            <button
                type="button"
                aria-label={title}
                aria-expanded={open}
                onClick={() => setOpen(o => !o)}
                className="flex items-center justify-center w-8 h-8 rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700 transition-colors shadow-sm"
            >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                    <circle cx="12" cy="5" r="2" /><circle cx="12" cy="12" r="2" /><circle cx="12" cy="19" r="2" />
                </svg>
            </button>
            {open && (
                <div className="absolute right-0 top-full mt-1.5 z-50 w-52 rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 shadow-lg py-3 px-4">
                    <p className="text-[11px] font-semibold text-gray-400 dark:text-slate-500 uppercase tracking-wider mb-2">{title}</p>
                    <div className="space-y-1">
                        {units.map(unit => (
                            <label key={unit.id} className="flex items-center gap-2 cursor-pointer py-0.5">
                                <input
                                    type="radio"
                                    name="displayUnit"
                                    checked={displayUnit === unit.id}
                                    onChange={() => { setDisplayUnit(unit.id); setOpen(false); }}
                                    className="w-3.5 h-3.5 text-blue-600 border-gray-300 focus:ring-blue-500"
                                />
                                <span className="text-[13px] text-gray-700 dark:text-slate-200">{unit.label}</span>
                            </label>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
