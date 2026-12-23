import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/events', {
    vi: { title: 'Lịch Sự Kiện Chứng Khoán & Lịch Kinh Tế: Cổ Tức, CPI, GDP, Fed', description: 'Lịch cổ tức, đại hội cổ đông, giao dịch nội bộ và lịch công bố CPI, GDP, PCE, việc làm Mỹ, lãi suất Fed theo giờ Việt Nam.' },
    en: { title: 'Vietnam Stock Events & Economic Calendar: Dividends, CPI, GDP, Fed', description: 'Dividends, shareholder meetings, and insider trades in Vietnam, plus release dates for CPI, GDP, PCE, US jobs, and Fed decisions.' },
});

export default function EventsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
