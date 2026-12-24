'use client';

import PageHeader from '@/components/layout/PageHeader';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import styles from './page.module.css';

export default function ContactContent() {
    const { lang } = useLanguage();
    const copy = translations[lang].staticPages.contact;

    return (
        <div className="page-shell">
            <PageHeader title={copy.title} accent={copy.accent} color="blue" subtitle={copy.eyebrow} showSubtitle />
            <div className={styles.content}>
                <section className={`${styles.section} ${styles.profile}`}>
                    <h2>{copy.profileTitle}</h2>
                    <p>{copy.bio}</p>
                    <p>{copy.education}</p>
                    <p>{copy.focus}</p>
                    <div className={styles.profileLinks}>
                        <a href="https://www.quanganh.org/" className={styles.link} target="_blank" rel="noreferrer">{copy.profileLink}</a>
                        <a href="https://orcid.org/0009-0007-7751-9352" className={styles.link} target="_blank" rel="noreferrer">ORCID</a>
                    </div>
                </section>
                <section className={styles.section}>
                    <h2>{copy.direct}</h2>
                    <div>
                        <div>{copy.developer} Anh Quang Le</div>
                        <div>Email: <a href="mailto:quanganh.ibd@gmail.com" className={styles.link}>quanganh.ibd@gmail.com</a></div>
                        <div>{copy.phone} <a href="tel:+84813601054" className={styles.link}>+84 813 601 054</a></div>
                    </div>
                </section>
                <section className={styles.section}>
                    <h2>{copy.support}</h2>
                    <p>{copy.supportText}</p>
                    <p>{copy.collaborate}</p>
                </section>
                <section className={`${styles.section} ${styles.profile}`}>
                    <h2>{copy.highlightsTitle}</h2>
                    <ul className={styles.highlights}>
                        <li>{copy.highlightResearch}</li>
                        <li>{copy.highlightPlatform}</li>
                        <li>{copy.highlightRecognition}</li>
                    </ul>
                </section>
            </div>
        </div>
    );
}
