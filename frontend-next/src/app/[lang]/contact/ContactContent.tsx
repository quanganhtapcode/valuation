'use client';

import PageHeader from '@/components/layout/PageHeader';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { papers, profileLinks } from '@/lib/profile';
import styles from './page.module.css';

const external = { className: styles.link, target: '_blank', rel: 'noopener noreferrer' };

export default function ContactContent() {
    const { lang } = useLanguage();
    const copy = translations[lang].staticPages.contact;

    return (
        <div className="page-shell">
            <PageHeader title={copy.title} accent={copy.accent} color="blue" subtitle={copy.role} showSubtitle />
            <div className={styles.content}>
                <section className={styles.section}>
                    <h2>{copy.aboutTitle}</h2>
                    {copy.about.map(text => <p key={text}>{text}</p>)}
                </section>
                <section className={styles.section}>
                    <h2>{copy.contactTitle}</h2>
                    <p>{copy.contactText}</p>
                    <div>
                        <div>Email: <a href="mailto:quanganh.ibd@gmail.com" className={styles.link}>quanganh.ibd@gmail.com</a></div>
                        <div>{copy.phone}: <a href="tel:+84813601054" className={styles.link}>+84 813 601 054</a></div>
                    </div>
                    <div className={styles.links}>
                        <a href={profileLinks.site} {...external}>{copy.site}</a>
                        <a href={profileLinks.cv} {...external}>{copy.cv}</a>
                        <a href={profileLinks.scholar} {...external}>Google Scholar</a>
                        <a href={profileLinks.orcid} {...external}>ORCID</a>
                        <a href={profileLinks.github} {...external}>GitHub</a>
                    </div>
                </section>
                <section className={`${styles.section} ${styles.wide}`}>
                    <h2>{copy.papersTitle}</h2>
                    <ul className={styles.rows}>
                        {papers.map(paper => (
                            <li key={paper.title}>
                                <h3 lang="en">{paper.url ? <a href={paper.url} {...external}>{paper.title}</a> : paper.title}</h3>
                                <p className={styles.meta}>
                                    {[copy.kinds[paper.kind], paper.venue, paper.coauthors ? `${copy.coauthors} ${paper.coauthors}` : copy.solo].filter(Boolean).join(' · ')}
                                </p>
                            </li>
                        ))}
                    </ul>
                </section>
                <section className={`${styles.section} ${styles.wide}`}>
                    <h2>{copy.projectsTitle}</h2>
                    <ul className={styles.rows}>
                        {copy.projects.map(project => (
                            <li key={project.name}>
                                <h3><a href={project.url} {...external}>{project.name}</a></h3>
                                <p>{project.text}</p>
                            </li>
                        ))}
                    </ul>
                </section>
                <section className={styles.section}>
                    <h2>{copy.educationTitle}</h2>
                    <ul className={styles.list}>{copy.education.map(text => <li key={text}>{text}</li>)}</ul>
                </section>
                <section className={styles.section}>
                    <h2>{copy.awardsTitle}</h2>
                    <ul className={styles.list}>{copy.awards.map(text => <li key={text}>{text}</li>)}</ul>
                </section>
            </div>
        </div>
    );
}
