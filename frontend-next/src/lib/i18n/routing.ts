import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { siteConfig } from '@/config/siteConfig';
import type { Lang } from '@/lib/i18n/translations';
import { isLang, languageAlternates, localizedPath } from '@/lib/i18n/localePath';

export { localizedPath } from '@/lib/i18n/localePath';

const ogLocales: Record<Lang, string> = { vi: 'vi_VN', en: 'en_US', cn: 'zh_CN' };
const imageAlts: Record<Lang, string> = {
    vi: 'Quang Anh – Nền tảng phân tích cổ phiếu Việt Nam',
    en: 'Quang Anh – Vietnam stock analysis platform',
    cn: 'Quang Anh – 越南股票分析平台',
};

export type LocalizedPageProps = { params: Promise<{ lang: string }> };

export async function getRequestLang(params: LocalizedPageProps['params']): Promise<Lang> {
    const { lang } = await params;
    if (!isLang(lang)) notFound();
    return lang;
}

type SeoCopy = { title: string; description: string; keywords?: string[] };

export async function createLocalizedMetadata(params: LocalizedPageProps['params'], path: string, copies: Record<Lang, SeoCopy>, options?: { type?: 'website' | 'article'; index?: boolean }): Promise<Metadata> {
    const lang = await getRequestLang(params);
    const copy = copies[lang];
    const canonical = localizedPath(path, lang);

    return {
        title: copy.title,
        description: copy.description,
        keywords: copy.keywords,
        alternates: {
            canonical,
            languages: languageAlternates(path),
        },
        robots: { index: options?.index !== false, follow: true },
        openGraph: {
            title: copy.title,
            description: copy.description,
            url: canonical,
            siteName: siteConfig.shortName,
            type: options?.type ?? 'website',
            locale: ogLocales[lang],
            alternateLocale: Object.values(ogLocales).filter(locale => locale !== ogLocales[lang]),
            images: [{ url: siteConfig.defaultOgImage, width: 512, height: 512, alt: imageAlts[lang] }],
        },
        twitter: { card: 'summary_large_image', title: copy.title, description: copy.description, images: [siteConfig.defaultOgImage] },
    };
}
