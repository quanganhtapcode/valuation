'use client';

import { useEffect, useState } from 'react';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { useI18n } from '@/contexts/LanguageContext';
import { API } from '@/lib/api';
import { apiFetch } from '@/lib/api/fetch';
import { localizedCopy } from '@/lib/i18n/copy';

type Kind = keyof typeof localizedCopy.vi.components_EconomicCalendar.kinds;
type FigureName = keyof typeof localizedCopy.vi.components_EconomicCalendar.figures;
type Country = 'all' | 'vn' | 'us';

interface Figure {
    name: string;
    actual: number | null;
    forecast: number | null;
    previous: number | null;
    unit: '%' | 'K' | '$B';
}

interface Release {
    kind: string;
    date: string;
    starts_at: string | null;
    period: string | null;
    importance: 'high' | 'medium';
    figures?: Figure[];
}

const NSO = { name: 'NSO', url: 'https://www.nso.gov.vn/lich-pho-bien-thong-tin/' };
const BLS = { name: 'BLS', url: 'https://www.bls.gov/schedule/' };
const BEA = { name: 'BEA', url: 'https://www.bea.gov/news/schedule' };
const PUBLISHERS: Partial<Record<string, { name: string; url: string }>> = {
    us_fomc: { name: 'Fed', url: 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm' },
    us_retail: { name: 'Census', url: 'https://www.census.gov/economic-indicators/calendar-listview.html' },
    us_cpi: BLS, us_ppi: BLS, us_jobs: BLS,
};

function vietnamToday(): string {
    return new Date(Date.now() + 7 * 3_600_000).toISOString().slice(0, 10);
}

function shiftMonth(month: string, by: number): string {
    const [year, number] = month.split('-').map(Number);
    return new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 7);
}

/** "2026-11" → "11/2026", "2026-Q4" → "Q4/2026". */
function formatPeriod(period: string): string {
    const [year, part] = period.split('-');
    return `${part}/${year}`;
}

function FigureTable({ figures }: { figures: Figure[] }) {
    const { lang, locale } = useI18n();
    const copy = localizedCopy[lang].components_EconomicCalendar;
    const show = (value: number | null, unit: Figure['unit']) => value === null
        ? '–'
        : copy.units[unit].replace('{value}', value.toLocaleString(locale, { minimumFractionDigits: unit === '%' ? 1 : 0, maximumFractionDigits: 2 }));
    const cell = 'py-1 pl-2 text-right align-top tabular-nums sm:w-32';

    return (
        <table className="mt-2 w-full text-xs sm:text-sm">
            <thead className="text-[11px] text-slate-500 sm:text-xs dark:text-slate-400">
                <tr>
                    <td />
                    <th scope="col" className={`${cell} font-medium`}>{copy.actual}</th>
                    <th scope="col" className={`${cell} font-medium`}>{copy.forecast}</th>
                    <th scope="col" className={`${cell} font-medium`}>{copy.previous}</th>
                </tr>
            </thead>
            <tbody>
                {figures.filter(figure => figure.name in copy.figures).map(({ name, actual, forecast, previous, unit }) => {
                    const surprise = actual === null || forecast === null ? 0 : Math.sign(actual - forecast);
                    const label = surprise > 0 ? copy.above : copy.below;
                    return (
                        <tr key={name} className="border-t border-slate-100 dark:border-slate-800">
                            <th scope="row" className="py-1 text-left font-normal text-slate-600 dark:text-slate-300">{copy.figures[name as FigureName]}</th>
                            <td className={`${cell} font-semibold text-slate-900 dark:text-slate-100`}>
                                {/* Neutral colour: a higher number is not always good news. */}
                                {surprise !== 0 && <span role="img" aria-label={label} title={label} className="mr-1 text-[10px] text-violet-600 dark:text-violet-400">{surprise > 0 ? '▲' : '▼'}</span>}
                                {show(actual, unit)}
                            </td>
                            <td className={`${cell} text-slate-600 dark:text-slate-300`}>{show(forecast, unit)}</td>
                            <td className={`${cell} text-slate-500 dark:text-slate-400`}>{show(previous, unit)}</td>
                        </tr>
                    );
                })}
            </tbody>
        </table>
    );
}

export default function EconomicCalendar() {
    const { lang, locale } = useI18n();
    const copy = localizedCopy[lang].components_EconomicCalendar;
    const [today] = useState(vietnamToday);
    const [month, setMonth] = useState(today.slice(0, 7));
    const [country, setCountry] = useState<Country>('all');
    const [highOnly, setHighOnly] = useState(false);
    const [retry, setRetry] = useState(0);
    const [result, setResult] = useState<{ month: string; releases: Release[] | null }>({ month: '', releases: [] });

    useEffect(() => {
        const controller = new AbortController();
        const [year, number] = month.split('-').map(Number);
        const lastDay = new Date(Date.UTC(year, number, 0)).getUTCDate();
        const compact = month.replace('-', '');
        apiFetch(API.ECONOMIC_EVENTS(`${compact}01`, `${compact}${lastDay}`), { signal: controller.signal })
            .then(response => {
                if (!response.ok) throw new Error(`Economic calendar HTTP ${response.status}`);
                return response.json();
            })
            .then((data: unknown) => {
                if (!Array.isArray(data)) throw new Error('Invalid economic calendar');
                if (!controller.signal.aborted) setResult({ month, releases: data as Release[] });
            })
            .catch(() => { if (!controller.signal.aborted) setResult({ month, releases: null }); });
        return () => controller.abort();
    }, [month, retry]);

    const loading = result.month !== month;
    const days = new Map<string, Release[]>();
    for (const release of result.releases ?? []) {
        if (!(release.kind in copy.kinds)) continue;
        if (country !== 'all' && !release.kind.startsWith(country)) continue;
        if (highOnly && release.importance !== 'high') continue;
        days.set(release.date, [...(days.get(release.date) ?? []), release]);
    }
    const dayLabel = (date: string) => new Date(`${date}T12:00:00Z`)
        .toLocaleDateString(locale, { weekday: 'long', day: '2-digit', month: '2-digit', timeZone: 'UTC' });
    const time = (startsAt: string) => new Date(startsAt)
        .toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' });
    const arrow = 'flex h-10 w-10 items-center justify-center rounded-lg text-xl text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800';
    const message = 'rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400';

    return (
        <section>
            <div className="mb-4 flex flex-wrap items-center gap-3">
                <div className="flex items-center rounded-lg border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900">
                    <button type="button" aria-label={copy.previousMonth} onClick={() => setMonth(shiftMonth(month, -1))} className={arrow}>‹</button>
                    <span className="min-w-20 text-center text-sm font-bold tabular-nums">{formatPeriod(month)}</span>
                    <button type="button" aria-label={copy.nextMonth} onClick={() => setMonth(shiftMonth(month, 1))} className={arrow}>›</button>
                </div>
                <SegmentedControl ariaLabel={copy.countryLabel} value={country} onChange={setCountry}
                    options={(['all', 'vn', 'us'] as const).map(id => ({ id, label: copy.countries[id] }))} />
                <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
                    <input type="checkbox" checked={highOnly} onChange={event => setHighOnly(event.target.checked)} className="accent-violet-600" />
                    {copy.highOnly}
                </label>
            </div>

            {loading ? (
                <div aria-busy="true" className="space-y-3">
                    {[0, 1, 2].map(item => <div key={item} className="h-28 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />)}
                </div>
            ) : result.releases === null ? (
                <div role="alert" className={message}>
                    {copy.failed}{' '}
                    <button type="button" onClick={() => { setResult({ month: '', releases: [] }); setRetry(value => value + 1); }}
                        className="font-semibold text-violet-600 dark:text-violet-400">{copy.retry}</button>
                </div>
            ) : days.size === 0 ? (
                <div className={message}>{copy.empty}</div>
            ) : (
                <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                    {[...days].map(([date, releases]) => (
                        <div key={date}>
                            <h2 className="flex items-center gap-2 border-y border-slate-100 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-200">
                                <span className="first-letter:uppercase">{dayLabel(date)}</span>
                                {date === today && <span className="rounded-full bg-violet-100 px-2 py-0.5 text-[11px] text-violet-700 dark:bg-violet-950/50 dark:text-violet-300">{copy.today}</span>}
                            </h2>
                            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                                {releases.map(release => {
                                    const publisher = PUBLISHERS[release.kind] ?? (release.kind.startsWith('vn') ? NSO : BEA);
                                    return (
                                        <li key={release.kind} className="px-4 py-3">
                                            <div className="flex items-start gap-3 sm:items-center sm:gap-4">
                                                <span className="w-16 shrink-0 text-xs font-medium tabular-nums text-slate-500 dark:text-slate-400 sm:w-20 sm:text-sm">
                                                    {release.starts_at ? time(release.starts_at) : copy.allDay}
                                                </span>
                                                <span className="w-7 shrink-0 text-xs font-bold uppercase text-slate-500 dark:text-slate-400">{release.kind.slice(0, 2)}</span>
                                                <span className="min-w-0 flex-1 text-sm">
                                                    <span className="font-medium text-slate-900 dark:text-slate-100">{copy.kinds[release.kind as Kind]}</span>
                                                    {release.period && <span className="block text-xs text-slate-500 dark:text-slate-400">{copy.period} {formatPeriod(release.period)}</span>}
                                                </span>
                                                {release.importance === 'high' && (
                                                    <span className="shrink-0 rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-700 dark:bg-red-950/40 dark:text-red-300">{copy.high}</span>
                                                )}
                                                <a href={publisher.url} target="_blank" rel="noopener noreferrer"
                                                    className="w-12 shrink-0 text-right text-xs text-violet-600 hover:underline dark:text-violet-400">{publisher.name}</a>
                                            </div>
                                            {!!release.figures?.length && <div className="sm:pl-[140px]"><FigureTable figures={release.figures} /></div>}
                                        </li>
                                    );
                                })}
                            </ul>
                        </div>
                    ))}
                </div>
            )}
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">{copy.note}</p>
        </section>
    );
}
