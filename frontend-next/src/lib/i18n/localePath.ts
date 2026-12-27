import type { Lang } from '@/lib/i18n/translations';

/** The URL prefix of each language and its locale for Intl, <html lang> and hreflang. */
export const locales: Record<Lang, string> = { vi: 'vi-VN', en: 'en-US', cn: 'zh-CN' };
export const supportedLanguages = Object.keys(locales) as Lang[];

export function isLang(value: string | undefined | null): value is Lang {
    return value === 'vi' || value === 'en' || value === 'cn';
}

/** API content exists in Vietnamese and English only; every other language reads the English. */
export function dataLang(lang: Lang): 'vi' | 'en' {
    return lang === 'vi' ? 'vi' : 'en';
}

export function localizedPath(pathname: string, lang: Lang): string {
    const path = pathname.startsWith('/') ? pathname : `/${pathname}`;
    const withoutLocale = path.replace(/^\/(vi|en|cn)(?=\/|$)/, '') || '/';
    return `/${lang}${withoutLocale === '/' ? '' : withoutLocale}`;
}

/** The hreflang links of a page, for its metadata and the sitemap. */
export function languageAlternates(path: string, origin = ''): Record<string, string> {
    return Object.fromEntries([
        ...supportedLanguages.map(lang => [locales[lang], origin + localizedPath(path, lang)]),
        ['x-default', origin + localizedPath(path, 'vi')],
    ]);
}

/** Match stock details with or without the locale prefix. */
export function isStockDetailPath(pathname: string | null | undefined): boolean {
    return /^\/(?:(?:vi|en|cn)\/)?stock\//.test(pathname || '');
}

/** Match the home page with or without the locale prefix. */
export function isHomePath(pathname: string | null | undefined): boolean {
    return /^\/(?:vi|en|cn)?\/?$/.test(pathname || '');
}
