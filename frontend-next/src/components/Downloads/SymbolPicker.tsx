'use client';

import { useMemo, useRef, useState } from 'react';
import { useOutsideTap } from '@/hooks/useOutsideTap';

export type SymbolOption = { symbol: string; name: string };

export const splitSymbols = (text: string) => [...new Set(text.toUpperCase().split(/[\s,;]+/).filter(Boolean))];

/** Upper case without Vietnamese marks, so "lai suat" finds "lãi suất". */
const plain = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toUpperCase();

/** What follows the last comma: a name such as "lãi suất" can then be searched with its spaces. */
const typing = (value: string) => (value.split(/[,;]/).at(-1) ?? '').trim().toUpperCase();

const nothing: { suggestions: SymbolOption[]; term: string } = { suggestions: [], term: '' };

/** Options for the part being typed, and that part, which the chosen symbol replaces. */
function suggest(value: string, options: SymbolOption[], codes: Set<string>): typeof nothing {
    const typed = typing(value);
    const lastWord = typed.split(/\s+/).at(-1) ?? '';
    // A space after a known symbol means that symbol is done.
    if (/\s$/.test(value) && codes.has(lastWord)) return nothing;
    // The one being typed stays in the list, also when complete.
    const chosen = new Set(splitSymbols(value.slice(0, value.trimEnd().length - lastWord.length)));
    const free = options.filter(item => !chosen.has(item.symbol.toUpperCase()));
    if (!typed) return options.length <= 100 ? { suggestions: free, term: '' } : nothing;
    const find = (text: string) => {
        const starts = free.filter(item => item.symbol.toUpperCase().startsWith(text))
            .sort((a, b) => Number(b.symbol.toUpperCase() === text) - Number(a.symbol.toUpperCase() === text));
        const contains = free.filter(item => !starts.includes(item) && plain(`${item.symbol} ${item.name}`).includes(plain(text)));
        return [...starts, ...contains].slice(0, 20);
    };
    // The whole phrase first, as in "lãi suất"; then the last word, as in "VCB FP".
    const phrase = find(typed);
    return phrase.length || lastWord === typed ? { suggestions: phrase, term: typed } : { suggestions: find(lastWord), term: lastWord };
}

/** A text field for several symbols, with suggestions by symbol or name for the one being typed. */
export default function SymbolPicker({ value, onChange, options, label, hint, unknownText, unlimited }: {
    value: string; onChange: (value: string) => void; options: SymbolOption[]; label: string; hint: string; unknownText: string; unlimited?: boolean;
}) {
    const [open, setOpen] = useState(false);
    const codes = useMemo(() => new Set(options.map(item => item.symbol.toUpperCase())), [options]);
    const symbols = splitSymbols(value);
    const lastWord = typing(value).split(/\s+/).at(-1) ?? '';
    const { suggestions, term } = useMemo(() => open ? suggest(value, options, codes) : nothing, [open, value, options, codes]);
    const unknown = open || !options.length ? [] : symbols.filter(symbol => !codes.has(symbol));

    const add = (symbol: string) => {
        const text = value.trimEnd();
        const before = text.slice(0, text.length - term.length).trimEnd();
        onChange(`${before ? `${before}${/[,;]$/.test(before) ? '' : ','} ` : ''}${symbol}, `);
        setOpen(false);
    };
    const leave = () => {
        setOpen(false);
        if (codes.has(lastWord)) onChange(`${value.trimEnd()}, `);
    };
    const box = useRef<HTMLDivElement>(null);
    useOutsideTap(box, open, leave);

    return (
        <div onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) leave(); }}>
            <div ref={box} className="relative">
                <input aria-label={label} value={value} maxLength={unlimited ? undefined : 2200} autoComplete="off" spellCheck={false}
                    placeholder={options.slice(0, 3).map(item => item.symbol).join(', ')}
                    onClick={() => setOpen(!codes.has(lastWord))} onFocus={() => setOpen(!codes.has(lastWord))} onKeyDown={event => { if (event.key === 'Escape') setOpen(false); }}
                    onChange={event => { onChange(event.target.value); setOpen(true); }}
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-base outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 sm:text-sm" />
                {suggestions.length > 0 && <div className="absolute z-10 mt-1 max-h-64 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-lg dark:border-slate-700 dark:bg-slate-900">
                    {suggestions.map(item => (
                        <button key={item.symbol} type="button" onMouseDown={event => event.preventDefault()} onClick={() => add(item.symbol)}
                            className="flex w-full items-baseline gap-3 px-3 py-2 text-left text-sm hover:bg-slate-50 dark:hover:bg-slate-800">
                            <b className="shrink-0">{item.symbol}</b><span className="truncate text-xs text-slate-500">{item.name}</span>
                        </button>
                    ))}
                </div>}
            </div>
            <p className="mt-1.5 text-xs text-slate-500">{hint}</p>
            {unknown.length > 0 && <p role="status" className="mt-1 text-xs text-amber-700 dark:text-amber-300">{unknownText.replace('{symbols}', unknown.join(', '))}</p>}
        </div>
    );
}
