import type { Lang } from '@/lib/i18n/translations';

export function isLang(value: string | undefined | null): value is Lang {
    return value === 'vi' || value === 'en';
}

export function localizedPath(pathname: string, lang: Lang): string {
    const path = pathname.startsWith('/') ? pathname : `/${pathname}`;
    const withoutLocale = path.replace(/^\/(vi|en)(?=\/|$)/, '') || '/';
    return `/${lang}${withoutLocale === '/' ? '' : withoutLocale}`;
}

/** Match stock details with or without the locale prefix. */
export function isStockDetailPath(pathname: string | null | undefined): boolean {
    return /^\/(?:vi\/|en\/)?stock\//.test(pathname || '');
}

/** Match the home page with or without the locale prefix. */
export function isHomePath(pathname: string | null | undefined): boolean {
    return /^\/(?:vi|en)?\/?$/.test(pathname || '');
}
