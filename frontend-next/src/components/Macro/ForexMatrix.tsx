'use client';

import { useEffect, useState } from 'react';
import { FF_FOREX_CHANNELS } from '@/app/[lang]/macro/config';
import { useLanguage } from '@/contexts/LanguageContext';
import { getFFWS, type FFPrice } from '@/lib/market/ffWS';
import { translations } from '@/lib/i18n/translations';

const currencies = ['USD', ...FF_FOREX_CHANNELS.map(({ label }) => label.replace('USD', '').replace('/', ''))];

export default function ForexMatrix({ snapshots }: { snapshots?: Map<string, FFPrice> }) {
    const { lang } = useLanguage();
    const [local, setLocal] = useState(new Map<string, FFPrice>());
    const subscribe = !snapshots;
    useEffect(() => {
        if (!subscribe) return;
        const ws = getFFWS();
        const unsubscribe = FF_FOREX_CHANNELS.map(({ channel }) =>
            ws.subscribe(channel, tick => setLocal(prev => new Map(prev).set(channel, tick))));
        return () => unsubscribe.forEach(stop => stop());
    }, [subscribe]);

    // Quote each currency in USD before calculating the row/column cross.
    const usd = new Map([['USD', 1]]);
    for (const { channel } of FF_FOREX_CHANNELS) {
        const price = (snapshots ?? local).get(channel)?.price;
        if (!price || price <= 0) continue;
        const [base, quote] = channel.split('/');
        if (base === 'USD') usd.set(quote, 1 / price);
        else usd.set(base, price);
    }

    return <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-right text-xs tabular-nums sm:text-sm">
            <caption className="p-3 text-left font-semibold">{translations[lang].macro.global.globalFx} · {lang === 'vi' ? 'Tỷ giá chéo' : lang === 'cn' ? '交叉汇率' : 'Cross rates'}</caption>
            <thead className="bg-slate-100 dark:bg-slate-800"><tr><th scope="col" className="p-3 text-left">1 ↓</th>
                {currencies.map(c => <th key={c} scope="col" className="p-3">{c}</th>)}
            </tr></thead>
            <tbody>{currencies.map(base => <tr key={base} className="border-t border-slate-100 hover:bg-cyan-50 dark:border-slate-800 dark:hover:bg-cyan-950">
                <th scope="row" className="sticky left-0 bg-slate-50 p-3 text-left dark:bg-slate-800">{base}</th>
                {currencies.map(quote => {
                    const a = usd.get(base), b = usd.get(quote);
                    return <td key={quote} className="px-3 py-2">{base === quote ? '—' : a && b ? (a / b).toFixed(quote === 'JPY' ? 2 : base === 'JPY' ? 6 : 4) : '…'}</td>;
                })}
            </tr>)}</tbody>
        </table>
    </div>;
}
