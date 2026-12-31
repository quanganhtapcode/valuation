import { apiFetch } from '@/lib/api/fetch';
import type { Metadata } from 'next';
import { BACKEND_API } from '@/lib/api/backend.server';
import { backendRequestHeaders } from '@/lib/api/headers';
import { createLocalizedMetadata } from '@/lib/i18n/routing';
import { fundsCopy } from '@/lib/funds/copy';
import type { FundSnapshot } from '@/lib/api/funds';
import FundsClient from './FundsClient';
import { Suspense } from 'react';
import Loading from '../loading';

export async function generateMetadata({ params }: { params: Promise<{ lang: string }> }): Promise<Metadata> {
    return createLocalizedMetadata(params, '/funds', {
        vi: { title: fundsCopy.vi.title, description: fundsCopy.vi.description },
        en: { title: fundsCopy.en.title, description: fundsCopy.en.description },
        cn: { title: `越南${fundsCopy.cn.title}`, description: fundsCopy.cn.description },
    });
}

async function FundsSnapshot() {
    let initial: FundSnapshot | null = null;
    try {
        const response = await apiFetch(`${BACKEND_API}/market/funds`, { headers: backendRequestHeaders, next: { revalidate: 3600 }, signal: AbortSignal.timeout(8000) });
        if (response.ok) {
            const data: FundSnapshot = await response.json();
            if (data.success && Array.isArray(data.data)) initial = data;
        }
    } catch { /* The client offers retry if the initial snapshot is unavailable. */ }
    return <FundsClient initial={initial} />;
}

export default function FundsPage() {
    return <Suspense fallback={<Loading />}><FundsSnapshot /></Suspense>;
}
