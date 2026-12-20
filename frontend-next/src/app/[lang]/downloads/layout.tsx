import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/downloads', {
    vi: { title: 'Tải Dữ Liệu Tài Chính Cổ Phiếu Việt Nam (Excel/CSV/Stata)', description: 'Tải báo cáo tài chính và dữ liệu cổ phiếu Việt Nam dạng Excel, CSV hoặc Stata theo mã, ngành hoặc toàn thị trường.' },
    en: { title: 'Download Vietnam Stock Financial Data (Excel/CSV/Stata)', description: 'Download Vietnamese stock financial statements and market data as Excel, CSV or Stata by ticker, industry, or market.' },
});

export default function DownloadsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
