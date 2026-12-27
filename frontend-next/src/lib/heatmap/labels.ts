import type { Lang } from '@/lib/i18n/translations';
import { sectorName } from '@/lib/stock/sectors';

/** The heatmap API groups by Vietnamese ICB sector names. */
export function heatmapSectorName(name: string, lang: Lang, vietnameseShortName?: string): string {
    return lang === 'vi' ? (vietnameseShortName ?? name) : sectorName(name, lang);
}
