import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/downloads', {
    vi: { title: 'Tải Dữ Liệu Tài Chính Cổ Phiếu Việt Nam (Excel/CSV/Stata)', description: 'Tải báo cáo tài chính và dữ liệu cổ phiếu Việt Nam dạng Excel, CSV hoặc Stata theo mã, ngành hoặc toàn thị trường.' },
    en: { title: 'Download Vietnam Stock Financial Data (Excel/CSV/Stata)', description: 'Download Vietnamese stock financial statements and market data as Excel, CSV or Stata by ticker, industry, or market.' },
    cn: { title: '下载越南股票财务数据（Excel/CSV/Stata）', description: '按股票、行业或全市场下载 Excel、CSV 或 Stata 格式的越南股票财务报表和市场数据。' },
});

export default function DownloadsLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
