'use client';

import { useEffect, useState } from 'react';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { useI18n } from '@/contexts/LanguageContext';
import { API } from '@/lib/api';
import { apiFetch } from '@/lib/api/fetch';
import { localizedCopy } from '@/lib/i18n/copy';

type Copy = typeof localizedCopy.vi.components_EconomicCalendar;
type ReleaseType = keyof Copy['types'];
type FigureName = keyof Copy['figures'];
type Country = keyof Copy['countries'];

interface Figure {
    name: string;
    actual: number | null;
    forecast: number | null;
    previous: number | null;
    unit: keyof Copy['units'];
}

interface Release {
    /** Country code and type, such as `us_cpi`. */
    kind: string;
    date: string;
    starts_at: string | null;
    period: string | null;
    importance: 'high' | 'medium';
    figures?: Figure[];
}

const COUNTRIES: Country[] = ['all', 'vn', 'us', 'eu', 'cn', 'jp', 'gb', 'kr'];
const SOURCES = [
    ['NSO', 'https://www.nso.gov.vn/lich-pho-bien-thong-tin/'],
    ['BLS', 'https://www.bls.gov/schedule/'],
    ['BEA', 'https://www.bea.gov/news/schedule'],
    ['Fed', 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'],
    ['TradingView', 'https://www.tradingview.com/economic-calendar/'],
];
/** Days with results that stay visible above today; earlier ones open on request. */
const RECENT_DAYS = 2;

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

function vietnamTime(startsAt: string): string {
    return new Date(startsAt).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' });
}

function FigureCells({ figure, headline = false }: { figure?: Figure; headline?: boolean }) {
    const { lang, locale } = useI18n();
    const copy = localizedCopy[lang].components_EconomicCalendar;
    // Headline numbers sit on the same line as the release name.
    const numberCell = `pb-2.5 pl-1 text-right align-top tabular-nums whitespace-nowrap ${headline ? 'pt-7' : 'pt-2.5'}`;
    if (!figure) return <><td className={numberCell}>–</td><td className={numberCell}>–</td><td className={numberCell}>–</td></>;

    const { actual, forecast, previous, unit } = figure;
    const show = (value: number | null) => value === null ? '–' : copy.units[unit].replace('{value}',
        value.toLocaleString(locale, { minimumFractionDigits: unit === '%' ? 1 : 0, maximumFractionDigits: unit === '$B' ? 1 : 2 }));
    const surprise = actual === null || forecast === null ? 0 : Math.sign(actual - forecast);
    const label = surprise > 0 ? copy.above : copy.below;
    return (
        <>
            <td className={`${numberCell} font-semibold text-slate-900 dark:text-slate-100`}>
                {/* Neutral colour: a higher number is not always good news. */}
                {surprise !== 0 && <span role="img" aria-label={label} title={label} className="mr-0.5 text-[9px] text-violet-600 dark:text-violet-400">{surprise > 0 ? '▲' : '▼'}</span>}
                {show(actual)}
            </td>
            <td className={`${numberCell} text-slate-600 dark:text-slate-300`}>{show(forecast)}</td>
            <td className={`${numberCell} text-slate-500 dark:text-slate-400`}>{show(previous)}</td>
        </>
    );
}

/** One line with the headline figure; the other figures open below it. */
function ReleaseRows({ release }: { release: Release }) {
    const { lang } = useI18n();
    const copy = localizedCopy[lang].components_EconomicCalendar;
    const [open, setOpen] = useState(false);
    const [headline, ...others] = (release.figures ?? []).filter(figure => figure.name in copy.figures);
    const code = release.kind.slice(0, 2);
    const meta = [release.starts_at && vietnamTime(release.starts_at), release.period && formatPeriod(release.period)].filter(Boolean).join(' · ');

    return (
        <>
            <tr className="border-t border-slate-100 dark:border-slate-800">
                <th scope="row" className="py-2.5 pl-3 text-left font-normal sm:pl-4">
                    <span className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                        <abbr title={copy.countries[code as Country]} className="font-bold uppercase no-underline">{code}</abbr>
                        <span className="whitespace-nowrap tabular-nums">{meta}</span>
                    </span>
                    <span className="block text-sm font-semibold leading-snug text-slate-900 dark:text-slate-100">
                        {copy.types[release.kind.slice(3) as ReleaseType]}
                        {release.importance === 'high' && <span role="img" aria-label={copy.high} title={copy.high} className="ml-1.5 inline-block size-1.5 rounded-full bg-red-500 align-middle" />}
                    </span>
                    {headline && <span className="block text-xs text-slate-500 dark:text-slate-400">{copy.figures[headline.name as FigureName]}</span>}
                    {others.length > 0 && (
                        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="py-1 text-xs font-medium text-violet-600 dark:text-violet-400">
                            {open ? copy.less : copy.more.replace('{count}', String(others.length))}
                        </button>
                    )}
                </th>
                <FigureCells figure={headline} headline />
            </tr>
            {open && others.map(figure => (
                <tr key={figure.name} className="bg-slate-50/70 dark:bg-slate-800/30">
                    <th scope="row" className="py-2.5 pl-3 text-left text-xs font-normal text-slate-600 sm:pl-4 dark:text-slate-300">{copy.figures[figure.name as FigureName]}</th>
                    <FigureCells figure={figure} />
                </tr>
            ))}
        </>
    );
}

export default function EconomicCalendar() {
    const { lang, locale } = useI18n();
    const copy = localizedCopy[lang].components_EconomicCalendar;
    const [today] = useState(vietnamToday);
    const [month, setMonth] = useState(today.slice(0, 7));
    const [country, setCountry] = useState<Country>('all');
    const [highOnly, setHighOnly] = useState(false);
    const [showEarlier, setShowEarlier] = useState(false);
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
        if (!(release.kind.slice(3) in copy.types)) continue;
        if (country !== 'all' && !release.kind.startsWith(country)) continue;
        if (highOnly && release.importance !== 'high') continue;
        days.set(release.date, [...(days.get(release.date) ?? []), release]);
    }
    const past = [...days.keys()].filter(date => date < today);
    const hidden = month === today.slice(0, 7) && !showEarlier ? past.slice(0, -RECENT_DAYS) : [];
    const dayLabel = (date: string) => new Date(`${date}T12:00:00Z`)
        .toLocaleDateString(locale, { weekday: 'long', day: 'numeric', month: copy.monthStyle as '2-digit' | 'short', timeZone: 'UTC' });
    const arrow = 'flex size-10 items-center justify-center rounded-lg text-xl text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800';
    const card = 'rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900';
    const message = `${card} p-8 text-center text-sm text-slate-500 dark:text-slate-400`;
    const heading = 'w-[4.25rem] pl-1 text-right text-[11px] font-medium text-slate-500 sm:w-32 sm:text-xs dark:text-slate-400';

    return (
        <section>
            <div className="mb-4 flex flex-wrap items-center gap-3">
                <div className="flex items-center rounded-lg border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900">
                    <button type="button" aria-label={copy.previousMonth} onClick={() => setMonth(shiftMonth(month, -1))} className={arrow}>‹</button>
                    <span className="min-w-20 text-center text-sm font-bold tabular-nums">{formatPeriod(month)}</span>
                    <button type="button" aria-label={copy.nextMonth} onClick={() => setMonth(shiftMonth(month, 1))} className={arrow}>›</button>
                </div>
                <button type="button" aria-pressed={highOnly} onClick={() => setHighOnly(!highOnly)}
                    className={`flex h-10 items-center gap-2 rounded-lg border px-3 text-sm font-semibold transition-colors ${highOnly
                        ? 'border-violet-600 bg-violet-50 text-violet-700 dark:bg-violet-950/40 dark:text-violet-300'
                        : 'border-slate-200 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'}`}>
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-red-500" />{copy.highOnly}
                </button>
                <SegmentedControl ariaLabel={copy.countryLabel} value={country} onChange={setCountry}
                    options={COUNTRIES.map(id => ({ id, label: copy.countries[id] }))} />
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
                <div className="space-y-3">
                    {hidden.length > 0 && (
                        <button type="button" onClick={() => setShowEarlier(true)}
                            className="h-10 w-full rounded-lg border border-slate-200 bg-white text-sm font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800">
                            {copy.earlier.replace('{count}', String(hidden.length))}
                        </button>
                    )}
                    {[...days].filter(([date]) => !hidden.includes(date)).map(([date, releases]) => (
                        <div key={date} className={`overflow-hidden ${card} ${date === today ? '!border-violet-400 dark:!border-violet-600' : ''}`}>
                            <table className="w-full table-fixed text-xs sm:text-sm">
                                <thead className="bg-slate-50 dark:bg-slate-800/50">
                                    <tr>
                                        <th scope="col" className="py-2 pl-3 text-left text-[13px] font-semibold leading-tight text-slate-700 sm:pl-4 sm:text-sm dark:text-slate-200">
                                            <span className="inline-block first-letter:uppercase">{dayLabel(date)}</span>
                                            {date === today && <span className="ml-1.5 text-[11px] text-violet-700 dark:text-violet-300">{copy.today}</span>}
                                        </th>
                                        <th scope="col" className={heading}>{copy.actual}</th>
                                        <th scope="col" className={heading}>{copy.forecast}</th>
                                        <th scope="col" className={heading}>{copy.previous}</th>
                                        <td className="w-3 sm:w-4" />
                                    </tr>
                                </thead>
                                <tbody>{releases.map(release => <ReleaseRows key={release.kind} release={release} />)}</tbody>
                            </table>
                        </div>
                    ))}
                </div>
            )}
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                {copy.note} {copy.sources}:{' '}
                {SOURCES.map(([name, url], index) => (
                    <span key={name}>{index > 0 && ', '}<a href={url} target="_blank" rel="noopener noreferrer" className="text-violet-600 hover:underline dark:text-violet-400">{name}</a></span>
                ))}
            </p>
        </section>
    );
}
