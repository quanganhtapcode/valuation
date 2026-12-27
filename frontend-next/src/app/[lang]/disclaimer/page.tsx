import LegalDocument from '@/components/LegalDocument/LegalDocument';
import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/disclaimer', {
    vi: { title: 'Tuyên Bố Miễn Trừ Trách Nhiệm', description: 'Giới hạn trách nhiệm khi sử dụng dữ liệu, công cụ định giá và phân tích cổ phiếu trên Quang Anh Stocks.' },
    en: { title: 'Platform Disclaimer', description: 'Important limitations when using market data, valuation tools, and stock analysis on Quang Anh Stocks.' },
    cn: { title: '平台免责声明', description: '使用 Quang Anh Stocks 的市场数据、估值工具和股票分析时的重要限制。' },
}, { type: 'article' });

export default function DisclaimerPage() {
    return <LegalDocument document="disclaimer" />;
}
