'use client';

import { apiUrl } from '@/lib/api/core';

import { chartSeriesColors, chartTooltipClass } from '@/lib/chartTheme';
import { useEffect, useState } from 'react';
import {
    PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
} from 'recharts';
import { fetchAPI } from '@/lib/api';
import { useI18n } from '@/contexts/LanguageContext';
import { localizedCopy } from '@/lib/i18n/copy';

interface LoanItem {
    name: string;
    value: number;
}

interface LoanBreakdownData {
    years: number[];
    year: number | null;
    industry: LoanItem[];
    npl: LoanItem[];
}

const INDUSTRY_COLORS = chartSeriesColors;

const NPL_COLORS = ['#22c55e', '#facc15', '#f97316', '#ef4444', '#7f1d1d'];

/** English and Chinese for the group names the loan-breakdown API returns. */
const NAMES: Record<string, [en: string, cn: string]> = {
    'Thương mại': ['Trade', '贸易'],
    'Nông lâm nghiệp': ['Agriculture and forestry', '农林业'],
    'Sản xuất': ['Production', '生产'],
    'Chế biến, chế tạo': ['Processing and manufacturing', '加工制造'],
    'Điện, khí đốt': ['Electricity and gas', '电力与燃气'],
    'Cấp nước, xử lý rác': ['Water supply and waste treatment', '供水与垃圾处理'],
    'Khai khoáng': ['Mining', '采矿'],
    'Xây dựng': ['Construction', '建筑'],
    'Dịch vụ cá nhân': ['Personal services', '个人服务'],
    'Y tế': ['Healthcare', '医疗'],
    'Giải trí': ['Entertainment', '娱乐'],
    'Dịch vụ khác': ['Other services', '其他服务'],
    'Vận tải, kho bãi': ['Transport and storage', '运输与仓储'],
    'Thông tin, TT': ['Information and communications', '信息与通信'],
    'Giáo dục': ['Education', '教育'],
    'Khoa học, CN': ['Science and technology', '科学与技术'],
    'Bất động sản': ['Real estate', '房地产'],
    'Khách sạn, nhà hàng': ['Hotels and restaurants', '酒店与餐饮'],
    'Tài chính': ['Finance', '金融'],
    'Ngành khác': ['Other industries', '其他行业'],
    'Khác': ['Remaining industries', '其余行业'],
    'Nhóm 1 - Đủ tiêu chuẩn': ['Group 1 - Standard', '第 1 组 - 正常'],
    'Nhóm 2 - Cần chú ý': ['Group 2 - Special mention', '第 2 组 - 关注'],
    'Nhóm 3 - Dưới tiêu chuẩn': ['Group 3 - Substandard', '第 3 组 - 次级'],
    'Nhóm 4 - Nghi ngờ': ['Group 4 - Doubtful', '第 4 组 - 可疑'],
    'Nhóm 5 - Có khả năng mất vốn': ['Group 5 - Potential loss', '第 5 组 - 损失'],
};

function pct(v: number, total: number): string {
    if (!total) return '0%';
    return `${((v / total) * 100).toFixed(1)}%`;
}

function CustomTooltip({ active, payload }: { active?: boolean; payload?: any[] }) {
    const { vnd } = useI18n();
    if (!active || !payload?.length) return null;
    const entry = payload[0];
    const name: string = entry.name;
    const value: number = entry.value;
    const total: number = entry.payload?.total ?? 0;
    return (
        <div className={chartTooltipClass}>
            <p className="font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong mb-0.5">{name}</p>
            <p className="text-tremor-content dark:text-dark-tremor-content">{vnd(value, value >= 1e12 ? 'trillion' : value >= 1e9 ? 'billion' : 'million')}</p>
            {total > 0 && (
                <p className="text-tremor-content-subtle dark:text-dark-tremor-content-subtle">{pct(value, total)}</p>
            )}
        </div>
    );
}

function PieSection({
    title,
    data,
    colors,
}: {
    title: string;
    data: LoanItem[];
    colors: string[];
}) {
    const total = data.reduce((s, d) => s + d.value, 0);
    const enriched = data.map(d => ({ ...d, total }));

    return (
        <div className="flex-1 min-w-0">
            <h4 className="text-xs font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong mb-2 text-center">
                {title}
            </h4>
            <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                    <Pie
                        data={enriched}
                        cx="50%"
                        cy="50%"
                        innerRadius={52}
                        outerRadius={80}
                        paddingAngle={2}
                        dataKey="value"
                        stroke="var(--chart-surface)"
                    >
                        {enriched.map((_, i) => (
                            <Cell key={i} fill={colors[i % colors.length]} />
                        ))}
                    </Pie>
                    <Tooltip content={<CustomTooltip />} />
                </PieChart>
            </ResponsiveContainer>
            {/* Legend */}
            <div className="mt-2 flex flex-col gap-1 px-1">
                {data.map((d, i) => (
                    <div key={i} className="flex items-center justify-between gap-2 text-[11px]">
                        <div className="flex items-center gap-1.5 min-w-0">
                            <span
                                className="h-2 w-2 flex-shrink-0 rounded-full"
                                style={{ backgroundColor: colors[i % colors.length] }}
                            />
                            <span className="truncate text-tremor-content dark:text-dark-tremor-content">{d.name}</span>
                        </div>
                        <span className="flex-shrink-0 font-medium tabular-nums text-tremor-content-strong dark:text-dark-tremor-content-strong">
                            {pct(d.value, total)}
                        </span>
                    </div>
                ))}
            </div>
        </div>
    );
}

export default function BankLoanBreakdown({ symbol }: { symbol: string }) {
    const { lang } = useI18n();
    const copy = localizedCopy[lang].components_StockDetail_BankLoanBreakdown;
    const translate = (items: LoanItem[]) => lang === 'vi' ? items : items.map(item => ({ ...item, name: NAMES[item.name]?.[lang === 'cn' ? 1 : 0] ?? item.name }));
    const [data, setData] = useState<LoanBreakdownData | null>(null);
    const [selectedYear, setSelectedYear] = useState<number | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(false);

    useEffect(() => {
        queueMicrotask(() => {
            setLoading(true);
            setError(false);
        });
        const yearParam = selectedYear ? `?year=${selectedYear}` : '';
        fetchAPI<LoanBreakdownData>(apiUrl(`/stocks/${symbol}/loan-breakdown${yearParam}`))
            .then((d: LoanBreakdownData) => {
                setData(d);
            })
            .catch(() => setError(true))
            .finally(() => setLoading(false));
    }, [symbol, selectedYear]);

    if (loading) {
        return (
            <div className="h-48 flex items-center justify-center text-xs text-tremor-content-subtle dark:text-dark-tremor-content-subtle animate-pulse">
                {copy.loading}
            </div>
        );
    }

    if (error || !data || (!data.industry.length && !data.npl.length)) {
        return (
            <div className="h-24 flex items-center justify-center text-xs text-tremor-content-subtle dark:text-dark-tremor-content-subtle">
                {copy.empty}
            </div>
        );
    }

    return (
        <div>
            {/* Header + year selector */}
            <div className="mb-4 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">
                    {copy.title}
                </h3>
                {data.years.length > 1 && (
                    <select
                        aria-label={copy.year}
                        value={selectedYear ?? data.year ?? ''}
                        onChange={e => setSelectedYear(Number(e.target.value))}
                        className="rounded-lg border border-tremor-border bg-tremor-background px-2 py-1 text-xs text-tremor-content-strong dark:border-dark-tremor-border dark:bg-dark-tremor-background dark:text-dark-tremor-content-strong"
                    >
                        {data.years.map(y => (
                            <option key={y} value={y}>{y}</option>
                        ))}
                    </select>
                )}
            </div>

            {/* Two pie charts side by side */}
            <div className="flex gap-4">
                {data.industry.length > 0 && (
                    <PieSection
                        title={copy.byIndustry}
                        data={translate(data.industry)}
                        colors={INDUSTRY_COLORS}
                    />
                )}
                {data.npl.length > 0 && (
                    <PieSection
                        title={copy.quality}
                        data={translate(data.npl)}
                        colors={NPL_COLORS}
                    />
                )}
            </div>
        </div>
    );
}
