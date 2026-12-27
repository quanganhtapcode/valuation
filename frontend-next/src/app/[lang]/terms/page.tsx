import LegalDocument from '@/components/LegalDocument/LegalDocument';
import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/terms', {
    vi: { title: 'Điều Khoản Sử Dụng', description: 'Quyền, nghĩa vụ và giới hạn khi sử dụng nền tảng phân tích và dữ liệu chứng khoán Quang Anh Stocks.' },
    en: { title: 'Terms of Service', description: 'Rights, responsibilities, and limits when using the Quang Anh Stocks analysis and market-data platform.' },
    cn: { title: '服务条款', description: '使用 Quang Anh Stocks 分析与市场数据平台的权利、责任和限制。' },
}, { type: 'article' });

export default function TermsPage() {
    return <LegalDocument document="terms" />;
}
