import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/events', {
    vi: { title: 'Lịch Sự Kiện Chứng Khoán & Lịch Kinh Tế: Cổ Tức, CPI, GDP, Fed', description: 'Lịch cổ tức, đại hội cổ đông, giao dịch nội bộ và lịch công bố CPI, GDP, PCE, việc làm Mỹ, lãi suất Fed theo giờ Việt Nam.' },
    en: { title: 'Vietnam Stock Events & Economic Calendar: Dividends, CPI, GDP, Fed', description: 'Dividends, shareholder meetings, and insider trades in Vietnam, plus release dates for CPI, GDP, PCE, US jobs, and Fed decisions.' },
    cn: { title: '越南股票事件与经济日历：分红、CPI、GDP、美联储', description: '越南上市公司的分红、股东大会和内部人交易，以及 CPI、GDP、PCE、美国就业和美联储决议的发布日期。' },
});

export default function EventsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
