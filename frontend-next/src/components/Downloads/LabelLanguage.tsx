import { localizedCopy } from '@/lib/i18n/copy';
import type { Lang } from '@/lib/i18n/translations';

type Props = {
    lang: Lang;
    value: string;
    onChange: (value: string) => void;
    format: string;
    market?: boolean;
};

export default function LabelLanguage({ lang, value, onChange, format, market }: Props) {
    const copy = localizedCopy[lang].components_Downloads_LabelLanguage;
    const hint = format === 'csv' ? (market ? copy.csvMarket : copy.csv) : format === 'xlsx' ? copy.xlsx : copy.dta;
    return (
        <label className="block text-sm font-medium">
            {copy.title}
            <select className="mt-2 block h-10 w-full rounded-lg border border-slate-300 bg-white px-3 dark:border-slate-700 dark:bg-slate-950"
                value={value} onChange={event => onChange(event.target.value)}>
                {market && format === 'csv' && <option value="">{copy.codesOnly}</option>}
                <option value="vi">Tiếng Việt</option>
                <option value="en">English</option>
            </select>
            {value && <small className="mt-1 block text-slate-500">{hint}</small>}
        </label>
    );
}
