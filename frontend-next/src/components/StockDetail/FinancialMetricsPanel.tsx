import styles from '../../app/[lang]/stock/[symbol]/page.module.css';
import { formatNumber } from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';

interface FinancialData {
    pe?: number;
    pb?: number;
    roe?: number;
    roa?: number;
    netProfitMargin?: number;
    grossMargin?: number;
    debtToEquity?: number;
    currentRatio?: number;
    marketCap?: number;
    sharesOutstanding?: number;
}

interface FinancialMetricsPanelProps {
    financials: FinancialData;
    price?: number;
    targetPrice?: number | null;
    companyDescription?: string;
    companyMeta?: string;
    isDescriptionExpanded?: boolean;
    onDescriptionExpandedChange?: (expanded: boolean) => void;
}

function formatRatio(value?: number, suffix = ''): string {
    if (value === undefined || value === null || value === 0) return '—';
    const normalised = suffix === '%' && Math.abs(value) < 1 ? value * 100 : value;
    return `${normalised.toFixed(suffix === '%' ? 1 : 2)}${suffix}`;
}

function formatCompact(value: number | undefined, lang: Lang): string {
    if (!value) return '—';
    if (value >= 1_000_000_000_000) return `${(value / 1_000_000_000_000).toFixed(1)} ${translations[lang].units.trillionVnd}`;
    if (lang === 'cn' && value >= 1e8) return `${(value / 1e8).toFixed(1)} 亿越南盾`;
    if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)} ${translations[lang].units.billionVnd}`;
    return formatNumber(value, { maximumFractionDigits: 0 });
}

/** A share count, not money: no VND unit. */
function formatShares(value: number | undefined, lang: Lang): string {
    if (!value) return '—';
    if (lang === 'cn' && value >= 1e8) return `${(value / 1e8).toFixed(1)} 亿`;
    if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)} ${translations[lang].units.billion}`;
    return formatNumber(value, { maximumFractionDigits: 0 });
}

export default function FinancialMetricsPanel({
    financials,
    price,
    targetPrice,
    companyDescription,
    companyMeta,
    isDescriptionExpanded = false,
    onDescriptionExpandedChange,
}: FinancialMetricsPanelProps) {
    const { lang } = useLanguage();
    const t = translations[lang].detail;
    const upside = targetPrice && price && price > 0
        ? ((targetPrice - price) / price) * 100
        : null;
    const recommendation = upside === null
        ? null
        : upside >= 15 ? t.recommendations.buy : upside >= 0 ? t.recommendations.hold : t.recommendations.reduce;
    const recommendationClass = upside !== null && upside >= 15
        ? 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:text-emerald-400 dark:bg-emerald-950/30 dark:border-emerald-900'
        : upside !== null && upside >= 0
            ? 'text-amber-700 bg-amber-50 border-amber-200 dark:text-amber-400 dark:bg-amber-950/30 dark:border-amber-900'
            : 'text-rose-700 bg-rose-50 border-rose-200 dark:text-rose-400 dark:bg-rose-950/30 dark:border-rose-900';
    const groups = [
        {
            title: t.valuation,
            metrics: [
                [t.marketCap, formatCompact(financials.marketCap, lang)],
                [t.sharesOutstanding, formatShares(financials.sharesOutstanding, lang)],
                ['P/E (TTM)', formatRatio(financials.pe)],
                ['P/B (TTM)', formatRatio(financials.pb)],
            ],
        },
        {
            title: t.profitability,
            metrics: [
                ['ROE', formatRatio(financials.roe, '%')],
                ['ROA', formatRatio(financials.roa, '%')],
                [t.netMargin, formatRatio(financials.netProfitMargin, '%')],
                [t.grossMargin, formatRatio(financials.grossMargin, '%')],
            ],
        },
        {
            title: t.financialHealth,
            metrics: [
                [t.debtToEquity, formatRatio(financials.debtToEquity)],
                [t.currentRatio, formatRatio(financials.currentRatio)],
            ],
        },
    ];

    return (
        <section className={`${styles.section} ${styles.sectionMetrics} ${styles.metricsPanel}`} aria-labelledby="financial-metrics-title">
            <div className={styles.metricsPanelHeader}>
                <h3 id="financial-metrics-title" className={styles.sectionTitle}>{t.indicators}</h3>
            </div>
            <div className={styles.indicatorHighlight}>
                <div className={styles.indicatorHighlightTop}>
                    <span>{t.referenceValuation}</span>
                    {recommendation && <span className={`${styles.recommendationBadge} ${recommendationClass}`}>{recommendation}</span>}
                </div>
                <dl>
                    <div>
                        <dt>{t.targetPrice}</dt>
                        <dd>{formatCompact(targetPrice ?? undefined, lang)}</dd>
                    </div>
                    <div>
                        <dt>{t.upsideDownside}</dt>
                        <dd className={upside === null ? undefined : upside >= 0 ? styles.positiveMetric : styles.negativeMetric}>
                            {upside === null ? '—' : `${upside >= 0 ? '+' : ''}${upside.toFixed(1)}%`}
                        </dd>
                    </div>
                </dl>
            </div>
            <div className={styles.metricGroups}>
                {groups.map((group) => (
                    <div key={group.title} className={styles.metricGroup}>
                        <h4>{group.title}</h4>
                        <dl>
                            {group.metrics.map(([label, value]) => (
                                <div key={label} className={styles.metricRow}>
                                    <dt>{label}</dt>
                                    <dd>{value}</dd>
                                </div>
                            ))}
                        </dl>
                    </div>
                ))}
            </div>
            <div className={styles.metricsProfile}>
                <div className={styles.metricsProfileHeader}>
                    <h4>{t.companyProfile}</h4>
                    {companyMeta && <span>{companyMeta}</span>}
                </div>
                {companyDescription ? (
                    <>
                        {/* Clamp with CSS so the full profile stays in the HTML. */}
                        <p className={isDescriptionExpanded || companyDescription.length <= 220 ? undefined : 'line-clamp-4'}>
                            {companyDescription}
                        </p>
                        {companyDescription.length > 220 && onDescriptionExpandedChange && (
                            <button type="button" onClick={() => onDescriptionExpandedChange(!isDescriptionExpanded)}>
                                {isDescriptionExpanded ? t.showLess : t.showMore}
                            </button>
                        )}
                    </>
                ) : (
                    <p className={styles.metricsProfileEmpty}>{t.profileUpdating}</p>
                )}
            </div>
        </section>
    );
}
