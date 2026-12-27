import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/earnings', {
    vi: { title: 'Doanh Nghiệp Vừa Công Bố Báo Cáo Tài Chính', description: 'Theo dõi doanh thu, lợi nhuận và tăng trưởng của các doanh nghiệp Việt Nam vừa công bố báo cáo tài chính.' },
    en: { title: 'Latest Vietnam Company Earnings Releases', description: 'Track revenue, net income, and growth for Vietnamese listed companies with newly published financial results.' },
    cn: { title: '越南上市公司最新财报', description: '跟踪刚公布财报的越南上市公司的营业收入、净利润和增长情况。' },
});

export default function EarningsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
