import { useSyncExternalStore } from 'react';
import { hnxPhase, type HnxPhase } from './exchange';

function subscribe(notify: () => void): () => void {
    const timer = setInterval(notify, 60_000);
    return () => clearInterval(timer);
}

/** Hydrates as 'open' because cached HTML may predate the change, then corrects itself. */
export function useHnxPhase(): HnxPhase {
    return useSyncExternalStore(subscribe, () => hnxPhase(), () => 'open');
}
