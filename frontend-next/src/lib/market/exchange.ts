// HNX-listed shares: last HNX session 23/12/2026, halted 24-25/12, on HOSE from
// 28/12/2026, when HNX-Index is discontinued. Vietnam calendar dates.
const HALT_DATE = '2026-12-24';
const MERGE_DATE = '2026-12-28';

export type HnxPhase = 'open' | 'halted' | 'merged';

export function hnxPhase(now: Date = new Date()): HnxPhase {
    const today = new Date(now.getTime() + 7 * 3_600_000).toISOString().slice(0, 10);
    return today >= MERGE_DATE ? 'merged' : today >= HALT_DATE ? 'halted' : 'open';
}

/** Exchange a share trades on now; cached catalogues may still say HNX. */
export function currentExchange(exchange: string | undefined, phase: HnxPhase = hnxPhase()): string {
    const code = (exchange || '').trim().toUpperCase();
    return code === 'HNX' && phase === 'merged' ? 'HOSE' : code;
}
