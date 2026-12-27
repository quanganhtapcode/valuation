import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/news', {
    vi: { title: 'Tin Tức Chứng Khoán Việt Nam Mới Nhất | HOSE, UPCOM', description: 'Tin tức doanh nghiệp, kết quả kinh doanh, cổ tức và diễn biến thị trường chứng khoán Việt Nam cập nhật liên tục.' },
    en: { title: 'Latest Vietnam Stock Market News | HOSE, UPCOM', description: 'Continuously updated Vietnamese market news, corporate disclosures, earnings, dividends, and VNINDEX developments.' },
    cn: { title: '越南股市最新新闻 | HOSE、UPCOM', description: '持续更新越南市场新闻、公司公告、业绩、分红和 VNINDEX 动态。' },
});

export default function NewsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
