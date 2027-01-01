'use client';

import { useEffect, useState } from 'react';
import MarketDownloads from '@/components/Downloads/MarketDownloads';
import { apiUrl } from '@/lib/api/core';
import { apiFetch } from '@/lib/api/fetch';
import type { Lang } from '@/lib/i18n/translations';
import type { Format, Query } from './api';
import type { Copy } from './copy';
import Financials, { type Ticker } from './Financials';

/** The datasets of the Downloads page without their limits; the files join the owner's own queue. */
export default function Datasets({ view, lang, copy, onFile }: {
    view: string; lang: Lang; copy: Copy; onFile: (query: Query, format: Format) => void;
}) {
    const [tickers, setTickers] = useState<Ticker[]>([]);
    useEffect(() => {
        // Without the list, symbols can still be typed in.
        apiFetch(apiUrl('/tickers'), { cache: 'force-cache' }).then(response => response.json())
            .then((data: { tickers?: Ticker[] } | Ticker[]) => setTickers(Array.isArray(data) ? data : data.tickers ?? [])).catch(() => {});
    }, []);

    const send = (kind: 'market' | 'financials') => (params: Record<string, string>) =>
        onFile({ export: kind, params }, params.format as Format);
    return <>
        <div role="tabpanel" id="master-panel-financials" aria-labelledby="master-tab-financials" hidden={view !== 'financials'}>
            <Financials lang={lang} copy={copy} tickers={tickers} onExport={send('financials')} />
        </div>
        <div role="tabpanel" id="master-panel-market" aria-labelledby="master-tab-market" hidden={view !== 'market'}>
            <MarketDownloads lang={lang} tickers={tickers} owner={{ onExport: send('market'), symbolHint: copy.symbolHint, excelHint: copy.excelHint }} />
        </div>
    </>;
}
