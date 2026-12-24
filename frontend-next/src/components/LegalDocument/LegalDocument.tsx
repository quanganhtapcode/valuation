'use client';

import PageHeader from '@/components/layout/PageHeader';
import Link from 'next/link';
import { useLanguage } from '@/contexts/LanguageContext';
import { legalContent, type LegalDocumentId } from '@/lib/i18n/legal';
import styles from './LegalDocument.module.css';

export default function LegalDocument({ document }: { document: LegalDocumentId }) {
    const { lang } = useLanguage();
    const copy = legalContent[lang][document];

    return (
        <div className="page-shell">
            <PageHeader title={copy.title} accent={copy.accent} color="blue" subtitle={copy.intro} showSubtitle>
                <p className={styles.meta}>{copy.updated} • {copy.readingTime}</p>
                <nav className={styles.documentNav} aria-label={copy.eyebrow}>
                    {(Object.keys(copy.nav) as LegalDocumentId[]).map((id) => (
                        <Link key={id} href={`/${lang}/${id}`} aria-current={id === document ? 'page' : undefined} className={id === document ? styles.active : undefined}>
                            {copy.nav[id]}
                        </Link>
                    ))}
                </nav>
            </PageHeader>

            <section className={styles.summary}>
                <h2>{copy.summaryLabel}</h2>
                <p>{copy.summary}</p>
            </section>

            <div className={styles.layout}>
                <aside className={styles.sidebar}>
                    <p>{copy.toc}</p>
                    <ol>
                        {copy.sections.map((section) => <li key={section.id}><a href={`#${section.id}`}>{section.title.replace(/^\d+\.\s*/, '')}</a></li>)}
                    </ol>
                </aside>
                <article className={styles.article}>
                    {copy.sections.map((section) => (
                        <section id={section.id} key={section.id} className={styles.section}>
                            <h2>{section.title}</h2>
                            {section.important && <p className={styles.important}>{section.important}</p>}
                            {section.paragraphs?.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
                            {section.bullets && <ul>{section.bullets.map((item) => <li key={item}>{item}</li>)}</ul>}
                        </section>
                    ))}
                </article>
            </div>
        </div>
    );
}
