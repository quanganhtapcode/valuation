import type { Metadata } from 'next';
import { headers } from 'next/headers';
import Master, { type Session } from '@/components/Master/Master';
import { copies } from '@/components/Master/copy';
import { askMaster } from '@/lib/api/master.server';
import { getRequestLang, type LocalizedPageProps } from '@/lib/i18n/routing';

// Rendered for each visit and never stored, unlike the public pages.
export const dynamic = 'force-dynamic';

export async function generateMetadata({ params }: LocalizedPageProps): Promise<Metadata> {
    const copy = copies[await getRequestLang(params)];
    return {
        title: `${copy.title} ${copy.accent}`, description: null, keywords: null, openGraph: null, twitter: null,
        robots: { index: false, follow: false, nocache: true, googleBot: { index: false, follow: false } },
    };
}

export default async function MasterPage({ params }: LocalizedPageProps) {
    const lang = await getRequestLang(params);
    let session: Session | null = null;
    try {
        const response = await askMaster('session', await headers(), { signal: AbortSignal.timeout(8000) });
        if (response.ok) session = await response.json() as Session;
    } catch {
        // The page shows that the server cannot be reached.
    }
    return <Master lang={lang} session={session} />;
}
