import type { ExportProgress } from '@/lib/exportJob';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';

export default function ExportStatus({ lang, progress }: { lang: Lang; progress: ExportProgress | null }) {
    const c = translations[lang].downloads;
    if (progress?.state === 'waiting') return c.waiting;
    return progress?.total ? `${c.creating} ${Math.floor(progress.done / progress.total * 100)}%` : c.creating;
}
