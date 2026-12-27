import LegalDocument from '@/components/LegalDocument/LegalDocument';
import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/privacy', {
    vi: { title: 'Chính Sách Quyền Riêng Tư', description: 'Cách Quang Anh Stocks xử lý tùy chọn trình duyệt, dữ liệu kỹ thuật và yêu cầu liên quan đến dữ liệu cá nhân.' },
    en: { title: 'Privacy Policy', description: 'How Quang Anh Stocks handles browser preferences, technical information, and personal-data requests.' },
    cn: { title: '隐私政策', description: 'Quang Anh Stocks 如何处理浏览器偏好、技术信息和个人数据请求。' },
}, { type: 'article' });

export default function PrivacyPage() {
    return <LegalDocument document="privacy" />;
}
