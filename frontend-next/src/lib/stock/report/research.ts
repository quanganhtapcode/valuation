import { apiUrl } from '../../api/config';
import type { Lang } from '@/lib/i18n/translations';

type Words = Record<Lang, string>;
export interface ThesisSource { publisher: string; title: string; url: string; date?: string }
export interface ThesisPoint { title: Words; text: Words; sources: ThesisSource[] }
const drivers = ['revenue', 'margin', 'capital', 'roe', 'cashflow'] as const;
export interface InvestmentPoint extends ThesisPoint {
    driver: typeof drivers[number];
    watch: Words;
}
export interface Research { symbol: string; asOf: string; points: InvestmentPoint[]; risks: ThesisPoint[] }

const MAX_AGE_DAYS = 180;
const DAY = 86_400_000;

function validDay(value: unknown): value is string {
    return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
        && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().startsWith(value);
}

function populated(value: unknown): value is string {
    return typeof value === 'string' && !!value.trim();
}

function validEntries(entries: unknown): entries is ThesisPoint[] {
    return Array.isArray(entries) && entries.length === 3 && entries.every((entry: ThesisPoint) =>
        (['vi', 'en', 'cn'] as const).every(lang => populated(entry?.title?.[lang]) && populated(entry?.text?.[lang]))
        && Array.isArray(entry.sources) && entry.sources.length >= 1 && entry.sources.length <= 3
        && entry.sources.every(source => populated(source?.publisher) && populated(source.title)
            && populated(source.url) && /^https?:\/\//i.test(source.url) && URL.canParse(source.url)
            && (source.date === undefined || validDay(source.date))));
}

function validPoints(points: unknown): points is InvestmentPoint[] {
    return validEntries(points) && points.every(point => {
        const { driver, watch } = point as InvestmentPoint;
        return drivers.includes(driver) && (['vi', 'en', 'cn'] as const).every(lang => populated(watch?.[lang]));
    });
}

/** Compare calendar days in Vietnam, including the entire 180th day. */
export function currentResearch(data: unknown, symbol: string, today: Date): Research | null {
    const research = data as Partial<Research> | null;
    if (research?.symbol !== symbol || !validDay(research.asOf)
        || !validPoints(research.points) || !validEntries(research.risks)) return null;
    const age = Math.floor((today.getTime() + 7 * 3_600_000) / DAY) - Date.parse(research.asOf) / DAY;
    return age >= 0 && age <= MAX_AGE_DAYS ? research as Research : null;
}

export async function loadResearch(symbol: string): Promise<Research | null> {
    const response = await fetch(apiUrl(`/stocks/${encodeURIComponent(symbol)}/thesis`), { cache: 'no-store' });
    return response.ok ? currentResearch(await response.json(), symbol, new Date()) : null;
}
