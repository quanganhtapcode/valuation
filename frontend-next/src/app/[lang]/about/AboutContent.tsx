'use client';

import Link from 'next/link';
import PageHeader from '@/components/layout/PageHeader';
import { localizedCopy } from '@/lib/i18n/copy';
import { useLanguage } from '@/contexts/LanguageContext';
import { localizedPath } from '@/lib/i18n/localePath';
import { profileLinks } from '@/lib/profile';
import { translations } from '@/lib/i18n/translations';
import styles from './page.module.css';

export default function AboutContent() {
    const { lang } = useLanguage();
    const copy = translations[lang].staticPages.about;

    return (
        <div className="page-shell">
            <PageHeader title={copy.title} accent={copy.titleAccent} color="blue" subtitle={copy.lead} showSubtitle />
            <section className={styles.section}>
                <div className={styles.grid}>
                    <div className={styles.card}><h3>{copy.precisionTitle}</h3><p>{copy.precisionText}</p></div>
                    <div className={styles.card}><h3>{copy.valuationTitle}</h3><p>{copy.valuationText}</p></div>
                </div>
            </section>
            <section className={styles.section}>
                <div className={styles.pillars}>
                    <div className={styles.pillar}><div className={styles.iconWrapper}>🔭</div><h4>{copy.clarity}</h4><p>{copy.clarityText}</p></div>
                    <div className={styles.pillar}><div className={styles.iconWrapper}>⚡</div><h4>{copy.speed}</h4><p>{copy.speedText}</p></div>
                    <div className={styles.pillar}><div className={styles.iconWrapper}>🛡️</div><h4>{copy.integrity}</h4><p>{copy.integrityText}</p></div>
                </div>
            </section>
            <section className={styles.profile} aria-labelledby="founder-profile">
                <div>
                    <p className={styles.profileEyebrow}>{localizedCopy[lang].app_lang_about_AboutContent.platformCreator}</p>
                    <h2 id="founder-profile">Lê Quang Anh</h2>
                    <p>
                        {localizedCopy[lang].app_lang_about_AboutContent.quangAnhBuildsProductsAndAnalysis}
                    </p>
                </div>
                <div className={styles.profileLinks}>
                    <Link href={localizedPath('/contact', lang)}>{localizedCopy[lang].app_lang_about_AboutContent.quangAnhProfile}</Link>
                    <a href={profileLinks.site} target="_blank" rel="noopener noreferrer">quanganh.org</a>
                </div>
            </section>
            <section className={styles.cta}>
                <h2>{copy.cta}</h2><p>{copy.ctaText}</p>
                <Link href={localizedPath('/', lang)} className={styles.ctaButton}>{copy.explore}</Link>
            </section>
        </div>
    );
}
