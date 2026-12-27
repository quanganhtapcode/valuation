import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/screener', {
    vi: { title: 'Lọc Cổ Phiếu Việt Nam: P/E, P/B, ROE, Tăng Trưởng', description: 'Bộ lọc cổ phiếu HOSE và UPCOM theo P/E, P/B, ROE, biên lợi nhuận, tăng trưởng và vốn hóa.' },
    en: { title: 'Vietnam Stock Screener: P/E, P/B, ROE & Growth', description: 'Screen HOSE and UPCOM stocks by valuation, ROE, margins, growth, market capitalization, and more.' },
    cn: { title: '越南股票选股器：P/E、P/B、ROE 与成长性', description: '按估值、ROE、利润率、增长率、市值等条件筛选 HOSE 和 UPCOM 股票。' },
});

export default function ScreenerLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
