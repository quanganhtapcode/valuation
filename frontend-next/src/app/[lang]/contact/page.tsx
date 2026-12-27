import ContactContent from './ContactContent';
import { siteConfig } from '@/config/siteConfig';
import { createLocalizedMetadata, getRequestLang, localizedPath, type LocalizedPageProps } from '@/lib/i18n/routing';
import { translations } from '@/lib/i18n/translations';
import { personJsonLd } from '@/lib/profile';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/contact', {
    vi: {
        title: 'Lê Quang Anh – Tác giả Quang Anh Stocks',
        description: 'Lê Quang Anh (Anh Quang Le) nghiên cứu tài chính và thị trường vốn Việt Nam, tác giả Quang Anh Stocks. Xem nghiên cứu, dự án, học vấn và thông tin liên hệ.',
    },
    en: {
        title: 'Anh Quang Le – Creator of Quang Anh Stocks',
        description: 'Anh Quang Le (Lê Quang Anh) researches finance and Vietnam’s capital markets and built Quang Anh Stocks. See research, projects, education and contact details.',
    },
    cn: { title: 'Anh Quang Le – Quang Anh Stocks 创建者', description: 'Anh Quang Le（Lê Quang Anh）研究金融与越南资本市场，并创建了 Quang Anh Stocks。查看研究、项目、教育背景和联系方式。' },
});

export default async function ContactPage({ params }: LocalizedPageProps) {
    const lang = await getRequestLang(params);
    const copy = translations[lang].staticPages.contact;
    const jsonLd = {
        '@context': 'https://schema.org',
        '@type': 'ProfilePage',
        url: siteConfig.url + localizedPath('/contact', lang),
        inLanguage: lang === 'cn' ? 'zh-CN' : lang,
        mainEntity: {
            ...personJsonLd(lang),
            description: copy.role,
            alumniOf: [
                { '@type': 'CollegeOrUniversity', name: 'University of St. Francis' },
                { '@type': 'CollegeOrUniversity', name: 'VNU University of Economics and Business' },
            ],
            knowsAbout: ['Digital finance', 'Banking', 'Financial inclusion', 'Market microstructure', 'Vietnam stock market', 'Stock valuation'],
        },
    };

    return (
        <>
            <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
            <ContactContent />
        </>
    );
}
