import type { Lang } from '@/lib/i18n/translations';

export const profileLinks = {
    site: 'https://www.quanganh.org/',
    cv: 'https://www.quanganh.org/cv',
    orcid: 'https://orcid.org/0009-0007-7751-9352',
    scholar: 'https://scholar.google.com/citations?user=JayxRIEAAAAJ',
    github: 'https://github.com/quanganhtapcode',
};

/** Paper titles stay in their published language on every version of the page. */
export const papers: { kind: 'journal' | 'chapter' | 'working'; title: string; venue?: string; coauthors?: string; url?: string }[] = [
    { kind: 'journal', title: 'Digital finance and funding pressure in Vietnamese banks', venue: 'Journal of Financial Economic Policy, 2026', coauthors: 'Thong T. Nguyen', url: 'https://doi.org/10.1108/jfep-07-2026-0380' },
    { kind: 'journal', title: 'The Impact of Financial Inclusion on Sustainable Development Goals in Asian countries', venue: 'Journal of International Commerce, Economics and Policy, 2026', coauthors: 'Thanh T. Pham, Ha T. Nguyen, Huyen T. Nguyen, Thanh T. Le', url: 'https://doi.org/10.1142/S1793993326500201' },
    { kind: 'chapter', title: 'Digital Payment Use and Certified Green Bond Issuance: Cross-Country Evidence from Findex Surveys', venue: 'Springer Climate', coauthors: 'Ngoc M. Le' },
    { kind: 'chapter', title: 'Can Financial inclusion withstand Compound Climate Loss? Emergency Coping and Account Disruption in Developing Asia', venue: 'Springer Climate', url: 'https://doi.org/10.2139/ssrn.7099618' },
    { kind: 'working', title: 'When Toxicity Measures Disagree: Order-Arrival Structure in Tokenized Prediction Markets', url: 'https://doi.org/10.2139/ssrn.6933527' },
    { kind: 'working', title: 'When Foreign Ownership Capacity Becomes Scarce: Stock-Level Investability and Trading Conditions in Vietnam', url: 'https://doi.org/10.2139/ssrn.7238041' },
    { kind: 'working', title: 'Foreign Investor Trading and Subsequent Market Order Imbalance: Evidence from Vietnam' },
];

const names: Record<Lang, { name: string; alternateName: string[] }> = {
    vi: { name: 'Lê Quang Anh', alternateName: ['Anh Quang Le', 'Quang Anh'] },
    en: { name: 'Anh Quang Le', alternateName: ['Lê Quang Anh', 'Quang Anh'] },
    cn: { name: 'Anh Quang Le', alternateName: ['Lê Quang Anh', 'Quang Anh'] },
};

/** Shared by the site-wide Organization data and the profile page, so search engines see one person. */
export function personJsonLd(lang: Lang) {
    return {
        '@type': 'Person',
        '@id': `${profileLinks.site}#person`,
        ...names[lang],
        url: profileLinks.site,
        sameAs: [profileLinks.orcid, profileLinks.scholar, profileLinks.github, 'https://sites.google.com/view/anhqle'],
    };
}
