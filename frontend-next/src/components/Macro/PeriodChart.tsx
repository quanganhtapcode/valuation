import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { chartAxisTick, chartCursor, chartTooltipStyle } from '@/lib/chartTheme';

export type Frequency = 'D' | 'M' | 'Q' | 'Y';
export const colors = ['#0891b2', '#e39322', '#8797b0'];

// Standard observations are dated on the last day of their reporting period.
export function shift(date: string, months: number) {
    const [year, month] = date.split('-').map(Number);
    return new Date(Date.UTC(year, month + months, 0)).toISOString().slice(0, 10);
}

export function periodLabel(date: string, frequency: Frequency) {
    if (!date) return '—';
    const [year, month, day] = date.split('-');
    if (frequency === 'Y') return year;
    if (frequency === 'Q') return 'Q' + Number(month) / 3 + '/' + year;
    return (frequency === 'D' ? day + '/' : '') + month + '/' + year;
}

type Props = {
    values: Record<string, number>;
    frequency: Frequency;
    seasonal: boolean;
    years: number[];
    dates: string[];
    comparison: string;
    unit: string;
    missing: string;
    format: (value: number) => string;
    compact: (value: number) => string;
    small: boolean;
    enlarged?: boolean;
};

export function PeriodChart({ values, frequency, seasonal, years, dates, comparison, unit, missing, format, compact, small, enlarged }: Props) {
    const current = dates[dates.length - 1];
    const height = small ? 92 : enlarged ? 264 : 186;
    const daily = frequency === 'D';
    const quarterly = frequency === 'Q';
    const axes = <>
        <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
        <YAxis hide={small} width={enlarged ? 'auto' : 55} tickCount={5} tick={chartAxisTick} tickFormatter={compact} axisLine={false} tickLine={false}
            domain={seasonal || daily ? ['auto', 'auto'] : [0, 'auto']} />
        {!small && <Tooltip cursor={chartCursor} contentStyle={chartTooltipStyle} formatter={value => format(Number(value))}
            labelFormatter={label => seasonal ? String(label) : periodLabel(String(label), frequency)} />}
    </>;
    const empty = <p style={{ height }} className="grid place-items-center text-center text-xs text-slate-500">{missing}</p>;
    const size = { height, initialDimension: { width: small ? 140 : 300, height } };
    const tick = small ? { ...chartAxisTick, fontSize: 10 } : chartAxisTick;
    if (seasonal) {
        const data = Array.from({ length: quarterly ? 4 : 12 }, (_, i) => {
            const month = (i + 1) * (quarterly ? 3 : 1);
            const point: Record<string, number | string> = { period: quarterly ? 'Q' + (i + 1) : String(month).padStart(2, '0') };
            for (const year of years) point[year] = values[shift(year + '-01', month - 1)];
            return point;
        });
        if (!data.some(point => years.some(year => point[year] != null))) return empty;
        return <ResponsiveContainer width="100%" {...size}>
            <LineChart data={data} margin={{ left: small ? 8 : 0, right: 9, top: 6 }}>
                {axes}
                <XAxis dataKey="period" interval={0} tick={tick} height={small ? 20 : 26} tickLine={false} axisLine={false}
                    ticks={small && !quarterly ? ['01', '04', '08', '12'] : undefined} />
                <ReferenceLine x={quarterly ? 'Q' + Number(current.slice(5, 7)) / 3 : current.slice(5, 7)}
                    stroke="var(--chart-muted)" strokeDasharray="3 4" />
                {years.map((year, i) => <Line key={year} dataKey={String(year)} name={String(year)}
                    stroke={colors[i]} strokeWidth={i ? 1.6 : 2.5} dot={{ r: small ? 1 : 2 }} isAnimationActive={false} />)}
            </LineChart>
        </ResponsiveContainer>;
    }
    const seriesDates = daily ? Object.keys(values).filter(d => d <= current).sort().slice(-120) : dates;
    const data = seriesDates.map(date => ({ date, value: values[date] }));
    if (!data.some(point => point.value != null)) return empty;
    const longSpan = daily && Date.parse(current) - Date.parse(seriesDates[0]) >= 365 * 86400000;
    const Chart = daily ? LineChart : BarChart;
    return <ResponsiveContainer width="100%" {...size}>
        <Chart data={data} margin={{ right: 6, top: 6 }}>
            {axes}
            <XAxis dataKey="date" tick={tick} tickLine={false} axisLine={false} height={small ? 20 : 26}
                minTickGap={small ? 8 : 16} tickFormatter={date => longSpan ? date.slice(5, 7) + '/' + date.slice(2, 4) : daily ? date.slice(8) + '/' + date.slice(5, 7)
                    : periodLabel(date, frequency).replace(/\/(\d{2})(\d{2})$/, '/$2')} />
            {daily ? <Line dataKey="value" name={unit} stroke={colors[0]} strokeWidth={2} dot={data.length === 1} isAnimationActive={false} />
                : <Bar dataKey="value" name={unit} isAnimationActive={false} radius={[2, 2, 0, 0]}>
                    {seriesDates.map(date => <Cell key={date} fill={date === current ? colors[0] : date === comparison ? colors[1] : '#8ccbd7'} />)}
                </Bar>}
        </Chart>
    </ResponsiveContainer>;
}
